"""Start the isolated ontology API on loopback with explicitly enabled test identities."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from api.app import create_app
from contracts.validate import load_catalog, VALIDATOR
from local_catalog import CatalogAccess
from publication import CatalogVersionNotFound, LocalPublicationStore, WorkflowActor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-test-identities", action="store_true")
    parser.add_argument("--seed-fixture", action="store_true")
    parser.add_argument("--web", action="store_true", help="Serve the built local ontology UI.")
    parser.add_argument(
        "--allow-mock-planning", action="store_true",
        help="Enable deterministic mock question planning and explicit fixture plan review; no model.",
    )
    parser.add_argument("--store", type=Path, help="Existing parent directory; defaults to temporary storage.")
    parser.add_argument("--port", type=int, default=8771)
    parser.add_argument(
        "--catalog-id", action="append", default=[],
        help="Additional approved catalog ID for all demo roles; repeat for multiple ontologies.",
    )
    parser.add_argument(
        "--use-case-id", action="append", default=[],
        help="Approved use-case ID for all demo roles; repeat for multiple use cases. Does not assign a version.",
    )
    args = parser.parse_args()
    if not args.allow_test_identities:
        parser.error("--allow-test-identities is required; this is not real authentication.")
    if not 1024 <= args.port <= 65535:
        parser.error("--port must be between 1024 and 65535.")
    identifier = VALIDATOR.evolve(schema={"$ref": "#/$defs/id"})
    if any(not identifier.is_valid(value) for value in args.catalog_id):
        parser.error("--catalog-id must match the catalog schema's ID format and length.")
    if any(not identifier.is_valid(value) for value in args.use_case_id):
        parser.error("--use-case-id must match the catalog schema's ID format and length.")
    web_root = Path(__file__).parent / "web/dist"
    if args.web and not (web_root / "index.html").is_file():
        parser.error("Build the UI first: npm --prefix ontology/web run build")

    import uvicorn

    fixture = load_catalog(Path(__file__).parent / "contracts/fixtures/supply-chain.catalog.json")
    catalog_id = fixture["catalog_id"]
    catalog_ids = frozenset({catalog_id, *args.catalog_id})
    actors = {
        f"demo-{role}": WorkflowActor(
            f"demo-{role}", frozenset({role}), catalog_ids, frozenset(args.use_case_id),
        )
        for role in ("editor", "reviewer", "publisher")
    }
    with TemporaryDirectory() as directory:
        store = LocalPublicationStore(args.store or Path(directory) / "publication.sqlite")
        if args.seed_fixture:
            editor = actors["demo-editor"]
            try:
                store.get_version(editor, catalog_id, fixture["catalog_version"])
            except CatalogVersionNotFound:
                store.save_draft(editor, fixture)
        fixture_access = CatalogAccess(
            frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}),
            frozenset({"DEMO-PROG-001"}),
        )
        app = create_app(
            store, test_actors=actors, allow_test_identities=True,
            fixture_access={key: fixture_access for key in actors},
            allow_mock_planning=args.allow_mock_planning,
        )
        if args.web:
            from fastapi.staticfiles import StaticFiles

            app.mount("/", StaticFiles(directory=web_root, html=True), name="ontology-ui")
        uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
