"""Single-process direct-TLS launch boundary, with no production trust adapter."""

import asyncio
import hashlib
import logging
import signal
import ssl
import sys
import threading
from contextlib import ExitStack, contextmanager
from datetime import timedelta
from pathlib import Path
from typing import Sequence
from uuid import uuid4

from .assembly import RuntimeAssembly, assemble
from .config import RuntimeFailure, absolute, check, load
from .custody import production_adapter


class LaunchSignals:
    """Keep graceful signal ownership until provider/integration cleanup ends."""

    def __init__(self):
        self.previous = {}
        self.pending = []
        self.server = None

    def __enter__(self):
        check(threading.current_thread() is threading.main_thread(),
              "signal-ownership-unavailable", 3)
        try:
            for signum in (signal.SIGINT, signal.SIGTERM):
                self.previous[signum] = signal.getsignal(signum)
                signal.signal(signum, self.received)
        except BaseException:
            for signum, handler in self.previous.items():
                signal.signal(signum, handler)
            raise RuntimeFailure("signal-ownership-unavailable", 3) from None
        return self

    def received(self, signum, frame):
        if signum not in self.pending:
            self.pending.append(signum)
        if self.server is not None:
            # Repeated signals never force_exit or interrupt bounded cleanup.
            self.server.should_exit = True

    def __exit__(self, exc_type, exc_value, traceback):
        for signum, handler in self.previous.items():
            signal.signal(signum, handler)
        # Replay only after the encompassing _serve finally, including close().
        for signum in self.pending:
            signal.raise_signal(signum)


def tls_context(runtime: RuntimeAssembly) -> ssl.SSLContext:
    """Validate detached bytes and load the same held no-follow file identities."""
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    from cryptography.x509.verification import PolicyBuilder, Store

    config = runtime.config
    chain = x509.load_pem_x509_certificates(config.tls_chain)
    roots = x509.load_pem_x509_certificates(config.ca_bundle)
    check(bool(chain) and bool(roots), "tls-refused", 4)
    leaf = chain[0]
    key = serialization.load_pem_private_key(config.tls_key, password=None)
    check((isinstance(key, rsa.RSAPrivateKey) and key.key_size >= 3072)
          or (isinstance(key, ec.EllipticCurvePrivateKey) and key.key_size >= 256),
          "tls-refused", 4)
    spki = lambda public: public.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    check(spki(key.public_key()) == spki(leaf.public_key()), "tls-refused", 4)
    for client in (runtime.root.obo_client, runtime.root.witness_client):
        certificate, _ = client.check()
        check(spki(leaf.public_key()) != spki(certificate.public_key()), "tls-role-exclusion", 4)
    for public in (runtime.root.signing_key, *runtime.root.approval_keys.values()):
        check(spki(leaf.public_key()) != spki(public.load()), "tls-role-exclusion", 4)
    for pem in runtime.root.human_signing_keys.values():
        check(spki(leaf.public_key()) != spki(serialization.load_pem_public_key(pem)),
              "tls-role-exclusion", 4)
    names = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    check(runtime.root.api_host in names.get_values_for_type(x509.DNSName),
          "tls-host-mismatch", 4)
    check(hashlib.sha256(leaf.public_bytes(serialization.Encoding.DER)).hexdigest()
          == config.envelope.tls.certificate_der_sha256, "tls-pin-mismatch", 4)
    now, error = runtime.clock()
    for instant in (now - timedelta(seconds=error), now + timedelta(seconds=error + 60)):
        verifier = (PolicyBuilder().store(Store(roots)).time(instant)
                    .build_server_verifier(x509.DNSName(runtime.root.api_host)))
        verifier.verify(leaf, chain[1:])
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.options |= ssl.OP_NO_COMPRESSION
    context.set_alpn_protocols(["http/1.1"])
    context.load_verify_locations(cadata=config.ca_bundle.decode("ascii"))
    context.verify_mode = ssl.CERT_NONE  # Human authentication remains pinned bearer/OBO.
    with ExitStack() as stack:
        paths = (config.envelope.tls.certificate_chain.path, config.envelope.tls.private_key.path)
        expected = (config.tls_chain, config.tls_key)
        descriptors = []
        for index, name in enumerate(paths):
            descriptor, info = stack.enter_context(
                config.files.opened(Path(name), private=index == 1))
            import os

            check(os.read(descriptor, 65537) == expected[index], "tls-file-changed", 4)
            os.lseek(descriptor, 0, os.SEEK_SET)
            descriptors.append(descriptor)
        # Linux /proc references held descriptors, never a new lookup of a key path.
        context.load_cert_chain(f"/proc/self/fd/{descriptors[0]}",
                                f"/proc/self/fd/{descriptors[1]}")
    return context


class LifespanGuard:
    """Post-claim gate before uvicorn startup can create a listening socket."""

    def __init__(self, runtime: RuntimeAssembly, signals: LaunchSignals | None = None):
        self.runtime = runtime
        self.app = runtime.app
        self.started = False
        self.failed = False
        self.server = None
        self.monitor = None
        self.tls_expiry = None
        self.signals = signals

    async def watch(self):
        try:
            while True:
                await asyncio.sleep(0.25)
                self.runtime.continuing()
                now, error = self.runtime.clock()
                check(now + timedelta(seconds=error + 60) < self.tls_expiry,
                      "tls-expired", 4)
        except asyncio.CancelledError:
            raise
        except BaseException:
            self.failed = True
            self.runtime.provider.stop()
            if self.server is not None:
                # Close listener/admission immediately; existing bounded cleanup
                # stays with the unchanged Boundary/Provider and uvicorn shutdown.
                self.server.should_exit = True
                for listener in getattr(self.server, "servers", ()):
                    listener.close()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "lifespan":
            return await self.app(scope, receive, send)

        async def guarded_send(message):
            if message["type"] == "lifespan.startup.complete":
                try:
                    check(self.signals is None or not self.signals.pending,
                          "launch-interrupted", 4)
                    check(not self.started, "launch-refused", 4)
                    self.runtime.post_claim()
                    check(self.signals is None or not self.signals.pending,
                          "launch-interrupted", 4)
                    self.started = True
                    self.monitor = asyncio.create_task(self.watch())
                except BaseException:
                    self.failed = True
                    self.runtime.provider.stop()
                    await send({"type": "lifespan.startup.failed", "message": "launch-refused"})
                    return
            elif message["type"] in ("lifespan.startup.failed", "lifespan.shutdown.failed"):
                self.failed = True
                message = {"type": message["type"], "message": "launch-refused"}
            await send(message)

        try:
            return await self.app(scope, receive, guarded_send)
        except BaseException:
            self.failed = True
            raise


async def serve(runtime: RuntimeAssembly) -> int:
    """Non-CLI typed seam; tests substitute external server/socket boundaries."""
    entered = False
    try:
        with LaunchSignals() as signals:
            entered = True
            return await _serve(runtime, signals)
    finally:
        if not entered:
            runtime.provider.stop()
            try:
                runtime.trust.close()
            except BaseException:
                raise RuntimeFailure("integration-cleanup-uncertain", 4) from None


async def _serve(runtime: RuntimeAssembly, signals: LaunchSignals) -> int:
    guard = LifespanGuard(runtime, signals)
    old_disable = logging.root.manager.disable
    loop = asyncio.get_running_loop()
    previous_handler = loop.get_exception_handler()
    server = None
    cleanup_failed = False

    def loop_failure(loop, context):
        # asyncio SSL/protocol callbacks otherwise expose peer/OS exception data.
        guard.failed = True
        runtime.provider.stop()
        if server is not None:
            server.should_exit = True
            for listener in getattr(server, "servers", ()):
                listener.close()

    logging.disable(logging.CRITICAL)
    loop.set_exception_handler(loop_failure)
    try:
        check(not signals.pending, "launch-interrupted", 4)
        runtime.prepare()
        check(not signals.pending, "launch-interrupted", 4)
        await runtime.audit({
            "correlation_id": str(uuid4()), "operation_id": str(uuid4()),
            "stage": "startup-preflight", "result": "checked", "events": 0,
        })
        context = tls_context(runtime)
        check(not signals.pending, "launch-interrupted", 4)
        from cryptography import x509

        guard.tls_expiry = x509.load_pem_x509_certificates(
            runtime.config.tls_chain)[0].not_valid_after_utc
        import uvicorn

        class DirectTLSConfig(uvicorn.Config):
            @property
            def is_ssl(self):
                return getattr(self, "ssl", None) is not None

        options = DirectTLSConfig(
            guard, host=runtime.config.envelope.tls.bind_ip,
            port=runtime.config.envelope.tls.port,
            loop="asyncio", http="h11", ws="none", lifespan="on",
            interface="asgi3", workers=1, reload=False,
            proxy_headers=False, forwarded_allow_ips="",
            access_log=False, log_config=None, log_level=None,
            use_colors=False, server_header=False, date_header=False,
            timeout_keep_alive=0, backlog=1, h11_max_incomplete_event_size=32768,
            timeout_graceful_shutdown=60, timeout_notify=1,
        )
        # Supply the already validated context. Config.load has no TLS paths to
        # reopen, no env file, no import string and no socket activation.
        options.load()
        options.ssl = context
        from uvicorn.lifespan.on import LifespanOn

        class OwnedLifespan(LifespanOn):
            task = None
            shutdown_task = None

            async def main(self):
                self.task = asyncio.current_task()
                await super().main()

            async def shutdown(self):
                if self.shutdown_task is None:
                    self.shutdown_task = asyncio.create_task(super().shutdown())
                await asyncio.shield(self.shutdown_task)

        class OwnedServer(uvicorn.Server):
            shutdown_task = None

            @contextmanager
            def capture_signals(self):
                # The outer owner spans prepare, serve, shutdown and trust.close.
                # Uvicorn must not restore/replay SIGTERM inside Server.serve().
                yield

            async def shutdown(self, sockets=None):
                if self.shutdown_task is None:
                    self.shutdown_task = asyncio.create_task(super().shutdown(sockets=sockets))
                await asyncio.shield(self.shutdown_task)

        options.lifespan_class = OwnedLifespan
        server = OwnedServer(options)
        guard.server = server
        signals.server = server
        check(not signals.pending, "launch-interrupted", 4)
        await server.serve()
        check(guard.started and server.started and not guard.failed and not signals.pending,
              "launch-refused", 4)
        return 0
    except RuntimeFailure:
        raise
    except (ImportError, ModuleNotFoundError):
        raise RuntimeFailure("runtime-prerequisite-unavailable", 3) from None
    except BaseException:
        raise RuntimeFailure("launch-refused", 4) from None
    finally:
        # Also covers start() raising before the factory's own try/finally.
        runtime.provider.stop()
        if server is not None:
            server.should_exit = True
            for listener in getattr(server, "servers", ()):
                listener.close()
            if hasattr(server, "servers"):
                try:
                    # Resume waiting for the same cleanup task, never restart
                    # the server/lifespan or repeat a native/provider operation.
                    await server.shutdown()
                except BaseException:
                    cleanup_failed = True
        if guard.monitor is not None:
            guard.monitor.cancel()
            try:
                await guard.monitor
            except asyncio.CancelledError:
                pass
        # uvicorn can return on startup/bind refusal without shutting down the
        # lifespan task. Never abandon the enabled factory in a caller's loop.
        lifespan_task = getattr(getattr(server, "lifespan", None), "task", None)
        if lifespan_task is not None and not lifespan_task.done():
            lifespan_task.cancel()
            try:
                await lifespan_task
            except asyncio.CancelledError:
                pass
            except BaseException:
                cleanup_failed = True
        try:
            runtime.trust.close()
        except BaseException:
            cleanup_failed = True
        loop.set_exception_handler(previous_handler)
        logging.disable(old_disable)
        if cleanup_failed:
            raise RuntimeFailure("integration-cleanup-uncertain", 4) from None


def main(argv: Sequence[str]) -> int:
    args = list(argv)
    if args in (["--help"], ["--version"]):
        from .__main__ import main as entry

        return entry(args)
    trust = None
    handed_off = False
    try:
        check(len(args) == 2 and args[0] == "--config", "invalid-arguments")
        path = absolute(args[1])
        config = load(path)
        # No production adapter: always fails here, before audit/latch/lifespan,
        # server construction, sockets, tokens or native connections.
        trust = production_adapter(config.envelope.trust_adapter)
        runtime = assemble(config, trust=trust)
        handed_off = True
        return asyncio.run(serve(runtime))
    except RuntimeFailure as error:
        print(error.code, file=sys.stderr)
        return error.status
    except (ImportError, ModuleNotFoundError):
        print("runtime-prerequisite-unavailable", file=sys.stderr)
        return 3
    except BaseException:
        print("launch-refused", file=sys.stderr)
        return 4
    finally:
        if trust is not None and not handed_off:
            try:
                trust.close()
            except BaseException:
                pass
