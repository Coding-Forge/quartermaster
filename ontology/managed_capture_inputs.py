"""Reconstruct retained inputs without discovery, paths or source access."""

import base64
import hashlib
from typing import Annotated, Literal

from pydantic import Field

from managed_canonical import require
from managed_contracts import Guid, Hash, Strict
from managed_import import PreparedDataset


class CaptureReference(Strict):
    name: Annotated[str, Field(min_length=1, max_length=128)]
    version: Annotated[str, Field(min_length=1, max_length=1024)]
    sha256: Hash
    length: Annotated[int, Field(ge=1, le=1048576)]
    encoding: Literal["utf-8"]
    kind: Literal["manifest", "capture", "float64-fidelity"]
    object_name: Annotated[str, Field(min_length=1, max_length=128)]
    source_uid: Guid

    def checked_bytes(self, objects):
        require(self.name in objects, "retained-capture-unavailable", 503)
        raw, version = objects[self.name]
        require(type(raw) is bytes and version == self.version and len(raw) == self.length
                and hashlib.sha256(raw).hexdigest() == self.sha256,
                "retained-capture-mismatch", 503)
        try:
            raw.decode("utf-8", errors="strict")
        except UnicodeError:
            require(False, "retained-capture-mismatch", 503)
        return raw


def references(proposed):
    values = proposed.get("retained_capture_references", [])
    require(type(values) is list and len(values) <= 64, "retained-capture-invalid")
    result = [CaptureReference.model_validate(value) for value in values]
    require(len({(r.source_uid, r.kind, r.object_name) for r in result}) == len(result),
            "retained-capture-invalid")
    return result


def dataset_document(proposed, objects=None):
    refs = references(proposed)
    if "dataset" not in proposed:
        require(not refs, "retained-capture-invalid")
        return proposed
    require(set(proposed) <= {"dataset", "initialization", "retained_capture_references"},
            "retained-capture-invalid")
    body = dict(proposed["dataset"])
    if refs:
        require(objects is not None and body["raw_manifest_base64"] == ""
                and body["raw_captures_base64"] == {}, "retained-capture-invalid")
        require(all(r.source_uid == body["mapping"]["source_uid"] for r in refs),
                "retained-capture-invalid")
        manifests = [r for r in refs if r.kind == "manifest"]
        require(len(manifests) == 1, "retained-capture-invalid")
        body["raw_manifest_base64"] = base64.b64encode(
            manifests[0].checked_bytes(objects)).decode("ascii")
        body["raw_captures_base64"] = {
            r.object_name: base64.b64encode(r.checked_bytes(objects)).decode("ascii")
            for r in refs if r.kind == "capture"
        }
        for ref in refs:
            ref.checked_bytes(objects)
    return body


def prepared_dataset(proposed, objects=None):
    from managed_canonical import canonical

    return PreparedDataset.model_validate_json(canonical(dataset_document(proposed, objects), 12582912))


def reference_dataset(dataset, refs):
    """Operator library seam. Retention already performed by approved custody.

    References replace bytes, not provenance or prepared records. They do not
    authorize persistence; the witness verifies every exact retained version.
    """
    checked = [CaptureReference.model_validate(r) for r in refs]
    body = dataset.model_dump(mode="json")
    body.update(raw_manifest_base64="", raw_captures_base64={})
    return {"dataset": body, "retained_capture_references": [
        r.model_dump(mode="json") for r in checked
    ]}
