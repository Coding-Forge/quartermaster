"""Real asset handlers must preload or offload filesystem hashing.

Tiny pinned HTML/JS are structural test assets, not a built-UI or TLS proof.
The application/router are real; unrelated transport/auth/store dependencies
are explicit doubles and must never be used for asset authentication.
"""

import asyncio
import hashlib
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import AsyncMock, create_autospec, patch

import httpx

ONTOLOGY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ONTOLOGY))

from api.managed import ManagedHttpDependencies, WebConfiguration
from api.managed_app import FACTORY_ID, ManagedComposition, create_app, wire_fingerprint
from managed_canonical import canonical
from managed_contracts import CONTRACT, MODE
from managed_store import ManagedStore


class ManagedAssetSchedulingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.assets = {
            "index.html": b"<!doctype html><title>test-only pinned index</title>",
            "auth/redirect.html": b"<!doctype html><title>test-only pinned redirect</title>",
            "assets/managed.js": b"/* test-only pinned executable asset */",
        }
        for relative, raw in self.assets.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        manifest = canonical({
            "build_id": "test-only-build", "mode": MODE, "contract": CONTRACT,
            "contract_fingerprint": wire_fingerprint(),
            "assets": {name: hashlib.sha256(raw).hexdigest() for name, raw in self.assets.items()},
        })
        (root / "managed-build.json").write_bytes(manifest)
        self.root = root
        self.authenticate, self.capabilities = AsyncMock(), AsyncMock()
        self.store = create_autospec(ManagedStore, instance=True, spec_set=True)
        dependencies = ManagedHttpDependencies(
            store=self.store, inspect_transport=AsyncMock(), authenticate=self.authenticate,
            capabilities=self.capabilities,
            web_configuration=WebConfiguration(
                tenant_id="00000000-0000-4000-8000-000000000001",
                client_id="00000000-0000-4000-8000-000000000002",
                api_scope="api://00000000-0000-4000-8000-000000000002/access_as_user",
                authority="https://login.microsoftonline.us/00000000-0000-4000-8000-000000000001",
                redirect_uri="https://managed.invalid/auth/redirect"),
            catalog_schema_bytes=(ONTOLOGY / "contracts/catalog.schema.json").read_bytes(),
        )
        self.app = create_app(ManagedComposition(
            factory_id=FACTORY_ID, public_origin="https://managed.invalid",
            asset_directory=root, asset_manifest_sha256=hashlib.sha256(manifest).hexdigest(),
            asset_build_id="test-only-build", contract_fingerprint=wire_fingerprint(),
        ), dependencies)

    async def test_index_redirect_and_generated_asset_never_read_or_hash_synchronously_on_event_loop(self):
        loop_thread = threading.get_ident()
        synchronous_reads, synchronous_hashes = [], []
        original_read, original_hash = Path.read_bytes, hashlib.sha256
        pinned_paths = {self.root / name for name in self.assets}

        def read(path):
            if path in pinned_paths and threading.get_ident() == loop_thread:
                synchronous_reads.append(str(path.relative_to(self.root)))
            return original_read(path)

        def hashed(raw=b"", *args, **kwargs):
            if raw in self.assets.values() and threading.get_ident() == loop_thread:
                synchronous_hashes.append(raw)
            return original_hash(raw, *args, **kwargs)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="https://managed.invalid",
        ) as client:
            with patch.object(Path, "read_bytes", read), \
                    patch("api.managed_app.hashlib.sha256", side_effect=hashed):
                responses = await asyncio.gather(*(
                    client.get(route) for route in ("/", "/auth/redirect", "/assets/managed.js")))
        for response, relative in zip(responses, self.assets, strict=True):
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.content, self.assets[relative])
        self.assertEqual(synchronous_reads, [], "asset filesystem reads blocked the ASGI loop")
        self.assertEqual(synchronous_hashes, [], "asset rehashing blocked the ASGI loop")
        self.authenticate.assert_not_awaited()
        self.capabilities.assert_not_awaited()
        self.assertEqual(self.store.mock_calls, [])

    async def test_preloading_or_offloading_never_serves_unpinned_changed_disk_bytes(self):
        # Either immutable preloaded bytes or a fail-closed revalidation is
        # valid; simply removing the request-time hash and using FileResponse
        # against a mutable filename is not.
        (self.root / "assets/managed.js").write_bytes(b"/* test-only unpinned mutation */")
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="https://managed.invalid",
        ) as client:
            response = await client.get("/assets/managed.js")
        if response.status_code == 200:
            self.assertEqual(response.content, self.assets["assets/managed.js"])
        else:
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "managed-assets-incompatible")


if __name__ == "__main__":
    unittest.main()
