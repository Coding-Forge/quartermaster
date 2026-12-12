"""Local semantic-context reader; policy records do not authenticate callers."""

from copy import deepcopy
from dataclasses import dataclass

from contracts.validate import load_catalog, validate_catalog


@dataclass(frozen=True)
class CatalogAccess:
    metadata_policy_refs: frozenset
    source_ids: frozenset
    program_ids: frozenset

    def __post_init__(self):
        for values in (self.metadata_policy_refs, self.source_ids, self.program_ids):
            if not isinstance(values, frozenset) or any(
                not isinstance(value, str) or not value.strip() for value in values
            ):
                raise ValueError("Catalog permissions must be immutable sets of nonempty identifiers.")


FixtureAccess = CatalogAccess


class LocalCatalog:
    def __init__(self, path, *, allow_draft=False):
        if type(allow_draft) is not bool:
            raise ValueError("Draft consumption must be explicitly enabled or disabled.")
        self._catalog = load_catalog(path)
        self._allow_draft = allow_draft

    @classmethod
    def from_published_document(cls, document):
        catalog = validate_catalog(deepcopy(document))
        if catalog["governance"]["status"] != "published":
            raise ValueError("A published catalog document is required.")
        reader = cls.__new__(cls)
        reader._catalog = catalog
        reader._allow_draft = False
        return reader

    def describe_source(self, access, source_id):
        if not isinstance(access, CatalogAccess):
            raise ValueError("Trusted catalog permissions are required.")
        catalog = self._catalog
        if (
            catalog["governance"]["metadata_policy_ref"] not in access.metadata_policy_refs
            or source_id not in access.source_ids
        ):
            raise PermissionError("Catalog metadata or source is not admitted for this fixture caller.")
        status = catalog["governance"]["status"]
        if status != "published" and not (status == "draft" and self._allow_draft):
            raise ValueError("A published catalog is required; drafts need explicit development opt-in.")
        source = next((item for item in catalog["sources"] if item["id"] == source_id), None)
        if source is None:
            raise PermissionError("Catalog metadata or source is not admitted for this fixture caller.")
        return deepcopy({
            "catalog_id": catalog["catalog_id"],
            "catalog_version": catalog["catalog_version"],
            "schema_version": catalog["schema_version"],
            "status": status,
            "development_draft": status == "draft",
            "metadata_policy_ref": catalog["governance"]["metadata_policy_ref"],
            "source": source,
            "entity_types": [
                item for item in catalog["entity_types"]
                if item["binding"]["source_id"] == source_id
            ],
            "relationship_types": [
                item for item in catalog["relationship_types"]
                if item["binding"]["source_id"] == source_id
            ],
        })
