"""Explicit isolated pilot launcher; no local-mode or runtime DDL switch."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "foundry/service"))
sys.path.insert(0, str(ROOT.parent / "foundry/tools"))

from pilot.settings import load_settings


def main():
    import uvicorn
    from api.cloud_pilot import create_app

    settings = load_settings()
    if settings is None:
        raise SystemExit("Synthetic cloud pilot disabled.")
    app = create_app(settings)
    uvicorn.run(app, host="0.0.0.0", port=8000, proxy_headers=False,
                access_log=False, server_header=False, log_level="warning")


if __name__ == "__main__":
    main()
