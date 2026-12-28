"""Supported, default-disabled managed entry: python ontology/managed_startup.py."""

import os
import sys

from managed_bootstrap import from_environment


def main():
    acquisition = None
    try:
        bootstrap = from_environment(os.environ)
        if bootstrap is None:
            return 0
        # Optional/cloud modules are deliberately imported ONLY after enablement.
        import logging
        from contextlib import asynccontextmanager
        from pathlib import Path
        import uvicorn
        from managed_materials import ProtectedAcquisition
        from managed_runtime import ManagedRuntime
        from managed_bootstrap import CONTAINER_PORT

        # No tokens/identifiers/remote diagnostics in SDK or generic access logs.
        logging.disable(logging.CRITICAL)
        acquisition = ProtectedAcquisition(bootstrap)
        acquisition.start_refresh()
        runtime = ManagedRuntime(
            repository_root=Path(__file__).resolve().parents[1], acquisition=acquisition)
        app = runtime.app
        original_lifespan = app.router.lifespan_context

        @asynccontextmanager
        async def lifespan(application):
            try:
                async with original_lifespan(application):
                    yield
            finally:
                await runtime.shutdown()

        app.router.lifespan_context = lifespan
        uvicorn.run(
            app, host="0.0.0.0", port=CONTAINER_PORT, workers=1, reload=False,
            proxy_headers=False, forwarded_allow_ips="", server_header=False,
            access_log=False, log_config=None, timeout_graceful_shutdown=15,
            **runtime.tls_options())
        return 0
    except Exception:
        # Never print exception details: they may contain resource IDs/secrets.
        print("managed-startup-failed", file=sys.stderr)
        return 1
    finally:
        if acquisition is not None:
            acquisition.close()


if __name__ == "__main__":
    raise SystemExit(main())
