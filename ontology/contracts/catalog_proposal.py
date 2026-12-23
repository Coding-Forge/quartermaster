"""Shape-check an offline proposal, never a catalog admission or source proof."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource

if __package__:
    from .validate import SCHEMA, unique_json_keys
else:
    from validate import SCHEMA, unique_json_keys


_SCHEMA = json.loads((Path(__file__).parent / "catalog-proposal-1.1.schema.json").read_text())
_REGISTRY = Registry().with_resource(SCHEMA["$id"], Resource.from_contents(SCHEMA))
_VALIDATOR = Draft202012Validator(_SCHEMA, registry=_REGISTRY, format_checker=FormatChecker())
_MAX_BYTES = 1_048_576


class CatalogProposalError(ValueError):
    """Fixed diagnostic for an invalid offline proposal."""


def _reject_constant(_value):
    raise ValueError("non-finite")


def check_proposal_shape(encoded: bytes) -> None:
    """Check only the draft's JSON shape; no semantics or authority are verified."""
    if type(encoded) is not bytes or not 0 < len(encoded) <= _MAX_BYTES:
        raise CatalogProposalError("invalid-proposal")
    try:
        proposal = json.loads(
            encoded.decode("utf-8"), object_pairs_hook=unique_json_keys,
            parse_constant=_reject_constant,
        )
        _VALIDATOR.validate(proposal)
    except (UnicodeError, ValueError, RecursionError, ValidationError):
        raise CatalogProposalError("invalid-proposal") from None
