"""Registered-worker component harness; real runtime/native lifecycle and app.

This is NOT a second application/store/reader or an alternate production
startup. The supported CMD has its separate image smoke. Stdin is a test-only
control channel for creating native jobs in the SAME runtime that serves the
real worker endpoint. It never adds a test HTTP route or sets registry/session
state. External witness/ODBC replies extend the frozen core boundary fixture.
"""

import asyncio
import base64
from copy import deepcopy
import hashlib
import json
import logging
import os
from pathlib import Path
import sys
import threading
from unittest.mock import patch

sys.path.insert(0, "/app/ontology")
sys.path.append("/test-contracts/managed")

import httpx
import pyodbc
from starlette.requests import Request
import uvicorn

from managed_bootstrap import Bootstrap
from managed_canonical import ManagedError, canonical, digest
from managed_contracts import MutationIntent
from managed_materials import ProtectedAcquisition
from managed_runtime import ManagedRuntime
from test_managed_acquisition import AsyncDownloadStream, encode
from test_managed_supported_startup_support import install_external_boundaries


class WitnessPrepareTransport(httpx.AsyncBaseTransport):
    """Only external witness prepare/owner-current are added to core HTTP."""

    def __init__(self, delegate, settings, prepared):
        self.delegate, self.settings, self.prepared = delegate, settings, prepared

    async def handle_async_request(self, request):
        prefix = self.settings["witness_origin"] + "/authority-foundation/v1/ontology/"
        if str(request.url) == prefix + "prepare":
            body = json.loads(request.content)
            if body["binding_reference"] != self.settings["binding_hash"]:
                raise AssertionError("unexpected external witness binding")
            raw = base64.b64decode(body["intent_base64"], validate=True)
            intent = MutationIntent.model_validate_json(raw)
            value = {
                "reference": "test-only-external-prepared:" + intent.request_uuid,
                "intent_hash": digest("request", {"intent": intent.model_dump(mode="json")}),
                "request_hash": intent.request_hash(), "binding_reference": body["binding_reference"],
            }
            self.prepared[intent.request_uuid] = value
            return httpx.Response(200, stream=AsyncDownloadStream([encode(value)]))
        if str(request.url) == prefix + "status":
            body = json.loads(request.content)
            if body.get("kind") == "prepared-current":
                expected = self.prepared[body["request_uuid"]]
                if (body["binding_reference"] != expected["binding_reference"]
                        or any(body[field] != expected[field]
                               for field in ("reference", "intent_hash", "request_hash"))):
                    raise AssertionError("changed external prepared owner")
                return httpx.Response(200, stream=AsyncDownloadStream([
                    encode({"reference": expected["reference"]})]))
        return await self.delegate.handle_async_request(request)

    async def aclose(self):
        await self.delegate.aclose()


class ConflictCursor:
    """Additional ODBC metadata only; no fabricated operational record rows."""

    def __init__(self, delegate, document):
        self.delegate, self.document = delegate, document
        self.special = False
        self.result = []

    @property
    def description(self):
        return self.names if self.special else self.delegate.description

    def execute(self, sql, *parameters):
        self.special, self.result, self.names = False, [], None
        if sql.startswith("DECLARE @r int; EXEC @r=sys.sp_getapplock") or sql == "COMMIT TRANSACTION":
            self.special = True
        elif sql.startswith("SELECT c.catalog_uid,v.version_uid,v.head_revision,r.state,r.document_hash,"):
            self.special = True
            raw = canonical(self.document)
            self.names = [(name,) for name in (
                "catalog_uid", "version_uid", "head_revision", "state",
                "document_hash", "source_manifest_hash", "document_bytes")]
            # Revision 2 is catalog lifecycle metadata. The unchanged actual
            # definition document is retained; no business rows are invented.
            self.result = [(
                "00000000-0000-4000-8000-000000000091",
                "00000000-0000-4000-8000-000000000092",
                2, "draft", hashlib.sha256(raw).hexdigest(), "1" * 64, raw)]
        else:
            self.delegate.execute(sql, *parameters)
        return self

    def fetchone(self):
        return (self.result.pop(0) if self.result else None) if self.special else self.delegate.fetchone()

    def fetchmany(self, limit):
        if not self.special:
            return self.delegate.fetchmany(limit)
        rows, self.result = self.result[:limit], self.result[limit:]
        return rows

    def nextset(self):
        return None if self.special else self.delegate.nextset()

    def close(self):
        self.delegate.close()


class ConflictConnection:
    def __init__(self, delegate, document):
        self.delegate, self.document = delegate, document

    @property
    def timeout(self):
        return self.delegate.timeout

    @timeout.setter
    def timeout(self, value):
        self.delegate.timeout = value

    def cursor(self):
        return ConflictCursor(self.delegate.cursor(), self.document)

    def close(self):
        self.delegate.close()


def main(fixture_path, response_path):
    fixture = json.loads(Path(fixture_path).read_text())
    settings = fixture["delivery"]["settings"]
    document = json.loads(Path("/test-contracts/fixtures/supply-chain.catalog.json").read_text())
    logging.disable(logging.CRITICAL)
    with install_external_boundaries(fixture_path) as boundaries:
        original_transport, original_connect = httpx.AsyncHTTPTransport, pyodbc.connect
        prepared = {}
        boundaries.enter_context(patch(
            "httpx.AsyncHTTPTransport",
            side_effect=lambda **kw: WitnessPrepareTransport(
                original_transport(**kw), settings, prepared)))
        boundaries.enter_context(patch(
            "pyodbc.connect", side_effect=lambda *args, **kw: ConflictConnection(
                original_connect(*args, **kw), document)))
        acquisition = ProtectedAcquisition(Bootstrap.parse(encode(fixture["delivery"]["bootstrap"])))
        acquisition.start_refresh()
        runtime = None
        active = {}
        try:
            runtime = ManagedRuntime(repository_root=Path("/app"), acquisition=acquisition)

            async def command(message):
                request_uuid = message["request_uuid"]
                if message["action"] == "register":
                    request = Request({
                        "type": "http", "method": "PUT", "scheme": "https", "path": "/",
                        "query_string": b"", "headers": [
                            (b"authorization", ("Bearer " + message["assertion"]).encode())],
                    })
                    subject = await runtime.native.authenticate(request)
                    store = await runtime.native.store_factory(request, subject)
                    target = {"catalog_id": document["catalog_id"],
                              "catalog_version": document["catalog_version"]}
                    dependencies = store.dependencies()
                    await dependencies.policy.admit(subject, "ontology.save-catalog", target)
                    reference = await dependencies.authority.current(
                        subject, "ontology.save-catalog", target)
                    tx = await dependencies.target.open(subject, "ontology.save-catalog")
                    try:
                        selection = await tx.read_selection(target, None)
                        intent = MutationIntent(
                            operation="ontology.save-catalog", operation_version="1",
                            request_uuid=request_uuid, subject=subject, target=target,
                            expected=selection.stamp, policy_reference=reference,
                            operator_approval_reference=None,
                            proposed={"expected_revision": 1,
                                      "expected_source_manifest_hash": tx.q.compiler.bundle_hash(),
                                      "catalog": deepcopy(document)})
                        reservation = await dependencies.authority.prepare(intent)
                        await dependencies.authority.prepared_current(reservation, intent)
                        try:
                            await tx.save_catalog(intent, reservation)
                        except ManagedError as error:
                            if error.status != 409 or error.code != "revision-conflict":
                                raise
                            conflict = error.code
                        else:
                            raise AssertionError("expected pre-dispatch catalog revision conflict")
                        if tx.effects_dispatched:
                            raise AssertionError("conflict dispatched a write")
                        active[request_uuid] = (tx, intent, reservation)
                        return {
                            "request_uuid": request_uuid, "conflict": conflict,
                            "effects_dispatched": tx.effects_dispatched,
                            "intent_hash": reservation.intent_hash,
                            "binding_reference": reservation.binding_reference,
                            "prepared_reference": reservation.reference,
                            "worker_reference": "00000000-0000-4000-8000-000000000098",
                        }
                    except BaseException:
                        await tx.close()
                        raise
                tx, intent, reservation = active[request_uuid]
                if message["action"] == "close":
                    if message.get("commit_boundary"):
                        # Exercise the REAL dispatch marker, not a manually set
                        # session flag. This must prohibit termination proof.
                        await tx.commit()
                    await tx.close()
                    return {
                        "request_uuid": request_uuid, "intent_hash": reservation.intent_hash,
                        "worker_reference": tx.closure_proof["reference"],
                        "closure": tx.closure_proof,
                        "binding_reference": reservation.binding_reference,
                        "prepared_reference": reservation.reference,
                    }
                raise AssertionError("unknown control action")

            def controller():
                for line in sys.stdin:
                    message = json.loads(line)
                    try:
                        value = {"ok": True, **asyncio.run(command(message))}
                    except BaseException:
                        value = {"ok": False, "code": "registered-worker-control-failed"}
                    value["command_id"] = message["command_id"]
                    temporary = Path(response_path + ".tmp")
                    temporary.write_text(json.dumps(value))
                    os.replace(temporary, response_path)

            control = threading.Thread(target=controller, daemon=True)
            control.start()
            # The SAME runtime, registry and actual worker application serve
            # the TCP endpoint. No test route or ASGI scope rewriting.
            uvicorn.run(
                runtime.app, host="0.0.0.0", port=8000, workers=1, reload=False,
                proxy_headers=False, forwarded_allow_ips="", server_header=False,
                access_log=False, log_config=None, timeout_graceful_shutdown=15,
                **runtime.tls_options())
            return 0
        finally:
            for tx, _, _ in active.values():
                if not tx.closed:
                    asyncio.run(tx.close())
            if runtime is not None:
                asyncio.run(runtime.shutdown())
            acquisition.close()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
