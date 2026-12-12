"""Exercise the local publication prototype with mock actors and temporary storage."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from contracts.validate import load_catalog
from publication import LocalPublicationStore, WorkflowActor


def main():
    catalog = load_catalog(
        Path(__file__).parent / "contracts/fixtures/supply-chain.catalog.json",
    )
    catalog_id, version = catalog["catalog_id"], catalog["catalog_version"]
    actors = {
        role: WorkflowActor(f"demo-{role}", frozenset({role}), frozenset({catalog_id}))
        for role in ("editor", "reviewer", "publisher")
    }
    with TemporaryDirectory() as directory:
        store = LocalPublicationStore(Path(directory) / "publication.sqlite")
        revision = store.save_draft(actors["editor"], catalog)
        for action, role in (
            ("validate", "editor"), ("review", "reviewer"), ("publish", "publisher"),
        ):
            getattr(store, action)(
                actors[role], catalog_id, version, expected_revision=revision,
            )
        release = store.read_published(actors["publisher"], catalog_id, version)
        store.retire(actors["publisher"], catalog_id, version, expected_revision=revision)
        print(json.dumps({
            "mode": "local-publication-prototype",
            "authentication": "mock-actors",
            "catalog_id": catalog_id,
            "catalog_version": version,
            "published_status": release["governance"]["status"],
            "final_state": store.get_version(actors["publisher"], catalog_id, version)["state"],
            "history": store.history(actors["publisher"], catalog_id, version),
        }, indent=2))


if __name__ == "__main__":
    main()
