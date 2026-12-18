"""Explicit managed ASGI composition. No pilot mutation or runtime initialization."""

from dataclasses import dataclass
import hashlib
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import FastAPI, Request
from starlette.responses import Response

from api.managed import (
    Capabilities, ManagedHttpDependencies, SchemaView, VersionItem, WebConfiguration,
    _failure, create_managed_router,
)
from managed_canonical import CODEC_FINGERPRINT, ManagedError, canonical, decode, require
from managed_contracts import (
    CONTRACT, MODE, PHYSICAL_VERSION, CatalogRecord, Conflict, CopyCatalog, DatasetSummary, Page,
    RecordView, RequestStatus, RevisionSummary, SaveCatalog,
)


FACTORY_ID = "ontology.api.managed_app.create_app"


def wire_fingerprint() -> str:
    """Public deterministic build input; not a runtime qualification assertion."""
    models = (Capabilities, WebConfiguration, SchemaView, CatalogRecord, Conflict,
              CopyCatalog, DatasetSummary, Page[VersionItem], Page[RecordView],
              Page[RevisionSummary], RequestStatus, SaveCatalog)
    return hashlib.sha256(canonical({
        "format": "ontology-managed-wire-fingerprint-v1", "contract": CONTRACT,
        "mode": MODE, "prefix": "/ontology/v1", "codec_fingerprint": CODEC_FINGERPRINT,
        "physical_version": PHYSICAL_VERSION,
        "envelope": {
            "success": ["mode", "contract", "request_id", "data"],
            "failure": ["mode", "contract", "request_id", "error"],
            "error": ["code", "outcome", "issues", "conflict"],
        },
        "models": {model.__name__: model.model_json_schema() for model in models},
    })).hexdigest()


@dataclass(frozen=True)
class ManagedComposition:
    factory_id: str
    public_origin: str
    asset_directory: Path
    asset_manifest_sha256: str
    asset_build_id: str
    contract_fingerprint: str


def _verified_assets(settings: ManagedComposition) -> dict[str, tuple[Path, bytes]]:
    require(settings.factory_id == FACTORY_ID
            and settings.contract_fingerprint == wire_fingerprint(),
            "managed-composition-incompatible")
    root = settings.asset_directory
    require(root.is_absolute() and root.is_dir()
            and not any(p.is_symlink() for p in (root, *root.parents)),
            "managed-assets-unavailable")
    manifest_path = root / "managed-build.json"
    require(manifest_path.is_file() and not manifest_path.is_symlink()
            and manifest_path.stat().st_size <= 65536,
            "managed-assets-unavailable")
    raw = manifest_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == settings.asset_manifest_sha256,
            "managed-assets-incompatible")
    manifest = decode(raw, 65536)
    require(set(manifest) == {"build_id", "mode", "contract", "contract_fingerprint", "assets"}
            and manifest["build_id"] == settings.asset_build_id
            and manifest["mode"] == MODE and manifest["contract"] == CONTRACT
            and manifest["contract_fingerprint"] == settings.contract_fingerprint,
            "managed-assets-incompatible")
    require(type(manifest["assets"]) is dict and "index.html" in manifest["assets"]
            and "auth/redirect.html" in manifest["assets"] and len(manifest["assets"]) <= 256,
            "managed-assets-incompatible")
    files, total_bytes = {}, 0
    for relative, expected_hash in manifest["assets"].items():
        path = PurePosixPath(relative)
        require(type(relative) is str and not path.is_absolute()
                and str(path) == relative and "\\" not in relative
                and all(part not in ("", ".", "..") for part in path.parts)
                and path.suffix in (".html", ".js", ".css", ".svg", ".woff2", ".ico"),
                "managed-assets-incompatible")
        filename = root.joinpath(*path.parts)
        require(filename.is_file() and not any(p.is_symlink() for p in
                (filename, *filename.parents)) and filename.stat().st_size <= 8388608,
                "managed-assets-unavailable")
        with filename.open("rb") as source:
            raw_asset = source.read(8388609)
        total_bytes += len(raw_asset)
        require(len(raw_asset) <= 8388608 and total_bytes <= 33554432
                and hashlib.sha256(raw_asset).hexdigest() == expected_hash,
                "managed-assets-incompatible")
        files[relative] = filename, raw_asset
    return files


def _assets(settings: ManagedComposition) -> dict[str, Path]:
    """Preserve the startup validation interface used by native composition."""
    return {relative: path for relative, (path, _) in _verified_assets(settings).items()}


def create_app(settings: ManagedComposition | None = None,
               dependencies: ManagedHttpDependencies | None = None, *, worker_status_app=None) -> FastAPI:
    require(settings is not None and dependencies is not None, "managed-composition-disabled")
    origin = urlsplit(settings.public_origin)
    require(origin.scheme == "https" and origin.hostname is not None
            and origin.username is None and origin.password is None
            and origin.path == "" and not origin.query and not origin.fragment
            and dependencies.web_configuration.redirect_uri == settings.public_origin + "/auth/redirect",
            "managed-origin-incompatible")
    # Preload the exact bytes that passed the manifest hashes BEFORE listening.
    # Requests never stat/read/hash the filesystem, nor adopt later file edits.
    verified = _verified_assets(settings)
    media_types = {
        ".html": "text/html", ".js": "text/javascript", ".css": "text/css",
        ".svg": "image/svg+xml", ".woff2": "font/woff2", ".ico": "image/vnd.microsoft.icon",
    }
    assets = {relative: (raw, media_types[path.suffix])
              for relative, (path, raw) in verified.items()}

    def current_asset(asset):
        content, media_type = asset
        return Response(content=content, media_type=media_type)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(create_managed_router(dependencies))
    if worker_status_app is not None:
        # Explicit server composition only; the worker application independently
        # requires the qualified witness client, actual human JWT and TLS.
        app.mount("/_ontology-worker", worker_status_app)
    csp = (
        "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; "
        "connect-src 'self' https://login.microsoftonline.us; "
        "frame-src 'self' https://login.microsoftonline.us; img-src 'self' data:; "
        "font-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'"
    )

    @app.middleware("http")
    async def transport(request: Request, call_next):
        # Exact protected transport policy is the same one used by the router,
        # including approved proxy topology; no new scheme/header trust.
        try:
            await dependencies.inspect_transport(request)
        except ManagedError as error:
            return _failure(str(uuid4()), error, request.method)
        except Exception:
            return _failure(str(uuid4()), ManagedError("transport-unavailable", 503), request.method)
        try:
            response = await call_next(request)
            if request.method in ("GET", "HEAD"):
                await dependencies.inspect_transport(request)
        except ManagedError as error:
            response = _failure(str(uuid4()), error, request.method)
        except Exception:
            response = _failure(str(uuid4()), ManagedError(
                "outcome-unknown" if request.method in ("PUT", "POST") else "store-unavailable",
                503), request.method)
        response.headers.update({
            "Cache-Control": "no-store", "X-Ontology-Contract": CONTRACT,
            "X-Ontology-Mode": MODE, "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": csp, "Referrer-Policy": "no-referrer",
            "Strict-Transport-Security": "max-age=31536000", "X-Frame-Options": "DENY",
        })
        if request.url.path == "/auth/redirect":
            response.headers["Content-Security-Policy"] = csp.replace(
                "frame-ancestors 'none'", "frame-ancestors 'self'",
            )
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
        return response

    @app.get("/", include_in_schema=False)
    async def index():
        return current_asset(assets["index.html"])

    @app.get("/auth/redirect", include_in_schema=False)
    async def redirect_document():
        return current_asset(assets["auth/redirect.html"])

    # Register only pinned generated assets, never a repository/static directory.
    def asset_endpoint(filename):
        async def serve():
            return current_asset(filename)
        return serve

    for relative, filename in assets.items():
        if relative in ("index.html", "auth/redirect.html"):
            continue
        app.add_api_route("/" + relative, asset_endpoint(filename),
                          methods=["GET"], include_in_schema=False)
    return app
