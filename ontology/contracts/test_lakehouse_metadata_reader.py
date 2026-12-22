"""Offline synthetic catalog facts only; neither provider nor verifier performs I/O."""

import dataclasses
import hashlib
import json
from pathlib import Path
import socket
import sys
import traceback
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lakehouse_metadata_reader as reader
import source_catalog as catalog
from source_catalog_import_intent import _parse_capture


GOLD = (
    "qm_gold_exposure_evidence", "qm_gold_program_exposure",
    "qm_gold_obsolescence_evidence", "qm_gold_supplier_risk_evidence",
    "qm_gold_material_readiness_evidence",
)
SILVER = (
    "qm_silver_program", "qm_silver_part", "qm_silver_bom",
    "qm_silver_purchase_order", "qm_silver_inventory_balance",
    "qm_silver_schedule_buffer", "qm_silver_program_demand",
    "qm_silver_inventory_allocation", "qm_silver_po_allocation",
)
OBJECTS = GOLD + SILVER
CAPTURE_ID = "12345678-1234-4234-8234-123456789abc"
TIME = "2026-12-21T12:34:56Z"


def binding():
    return reader.Binding(
        cloud="AzureUSGovernment",
        tenant_id="11111111-1111-4111-8111-111111111111",
        subscription_id="22222222-2222-4222-8222-222222222222",
        workspace_id="33333333-3333-4333-8333-333333333333",
        lakehouse_id="44444444-4444-4444-8444-444444444444",
        host="synthetic.high-datawarehouse.fabric.microsoft.us",
        database="SyntheticDatabase", source_id="synthetic-source",
        schema="dbo", allowlist=OBJECTS,
    )


def qualification(b):
    return reader.Qualification(
        binding_sha256=reader._binding_digest(b), query_sha256=reader.QUERY_SHA256,
        evidence_sha256="a" * 64, snapshot_sha256="b" * 64,
        government_identity_verified=True, exact_source_verified=True,
        read_only_verified=True, visibility_complete=True, constraints_complete=True,
        snapshot_consistent=True, bounded_timeout_verified=True,
    )


def column(table, ordinal, name):
    return (table, ordinal, name, "int", 0, 4, 10, 0, None, 56, 56,
            0, 0, 0, 0, 0, 0)


def metadata():
    return {
        "database": ((binding().database.encode("utf-16-le"),),),
        "visibility": ((1,),),
        "inventory": tuple((name, "U") for name in OBJECTS),
        "columns": tuple(column(name, 1, "SyntheticA") for name in OBJECTS),
        "indexes": (), "index_columns": (), "foreign": (), "foreign_columns": (),
    }


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.network = patch.object(socket.socket, "connect", side_effect=AssertionError("network"))
        self.network.start()
        self.addCleanup(self.network.stop)
        self.b = binding()
        self.q = qualification(self.b)
        self.data = metadata()
        self.session = Mock()
        self.session.fetch.side_effect = self.fetch
        self.provider = Mock()
        self.provider.open_readonly.return_value = self.session
        self.verifier = Mock()
        self.verifier.before_open.return_value = self.q
        self.verifier.verify_session.return_value = self.q

    def fetch(self, sql, parameters, *, max_rows, timeout_seconds):
        names = [name for name, query in reader._SQL.items() if query == sql]
        self.assertEqual(len(names), 1)
        name = names[0]
        self.assertEqual(parameters, () if name in ("database", "visibility") else ("dbo",))
        self.assertEqual(max_rows, reader._LIMITS[name] + 1)
        self.assertEqual(timeout_seconds, 5)
        return self.data[name]

    def capture(self, **overrides):
        kwargs = dict(enabled=True, binding=self.b, verifier=self.verifier,
                      provider=self.provider, capture_id=CAPTURE_ID, captured_at=TIME)
        kwargs.update(overrides)
        return reader.capture(**kwargs)

    def denied(self, code, **overrides):
        with self.assertRaises(reader.LakehouseReaderError) as caught:
            self.capture(**overrides)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def assert_cleaned(self):
        self.session.rollback.assert_called_once_with()
        self.session.close.assert_called_once_with()

    def test_exact_approved_inventory_and_complete_empty_v2_capture(self):
        self.assertEqual(reader.OBJECTS, OBJECTS)
        self.assertEqual(len(GOLD), 5)
        self.assertEqual(len(SILVER), 9)
        self.assertEqual(catalog.SALES_OBJECT_NAMES, (
            "Address", "Customer", "CustomerAddress", "Product", "ProductCategory",
            "ProductDescription", "ProductModelProductDescription", "SalesOrderDetail",
            "SalesOrderHeader",
        ))
        result = self.capture()
        parsed = _parse_capture(result.document)
        doc = json.loads(result.document)
        self.assertEqual(parsed.provenance.capture_contract, "source-capture-2.0.0")
        self.assertEqual(result.capture_sha256, hashlib.sha256(result.document).hexdigest())
        self.assertEqual({o["object_name"] for o in doc["objects"]}, set(OBJECTS))
        for obj in doc["objects"]:
            self.assertEqual(obj["schema_name"], "dbo")  # parser representation, not a physical claim
            for kind in ("primary_key", "unique_key", "foreign_key"):
                self.assertEqual(obj[kind + "_capture_state"], "complete")
                self.assertEqual(obj[kind + "s"], [])
        self.assertEqual(self.session.fetch.call_count, 2 * len(reader._SQL))
        self.provider.open_readonly.assert_called_once_with(self.b, timeout_seconds=10)
        self.assert_cleaned()

    def test_default_off_and_unqualified_never_contact_provider(self):
        self.denied("LAKEHOUSE_READER_DISABLED", enabled=False)
        self.denied("LAKEHOUSE_BINDING_REQUIRED", binding=None)
        self.denied("LAKEHOUSE_QUALIFICATION_REQUIRED", verifier=None)
        for field in ("government_identity_verified", "exact_source_verified",
                      "read_only_verified", "visibility_complete", "constraints_complete",
                      "snapshot_consistent", "bounded_timeout_verified"):
            for unknown in (False, None, 1):
                with self.subTest(field=field, unknown=unknown):
                    self.verifier.before_open.return_value = dataclasses.replace(self.q, **{field: unknown})
                    self.denied("LAKEHOUSE_QUALIFICATION_REQUIRED")
        for field, value in (("binding_sha256", "0" * 64), ("query_sha256", "0" * 64),
                             ("evidence_sha256", "invalid"), ("snapshot_sha256", "invalid")):
            with self.subTest(field=field):
                self.verifier.before_open.return_value = dataclasses.replace(self.q, **{field: value})
                self.denied("LAKEHOUSE_QUALIFICATION_REQUIRED")
        self.provider.open_readonly.assert_not_called()
        self.session.fetch.assert_not_called()

    def test_binding_allowlist_identity_and_dbo_representation_rejected_before_provider(self):
        cases = [
            ({"schema": "other"}, "LAKEHOUSE_V2_REPRESENTATION_UNSUPPORTED"),
            ({"schema": ""}, "LAKEHOUSE_BINDING_INVALID"),
            ({"allowlist": OBJECTS[:-1]}, "LAKEHOUSE_BINDING_INVALID"),
            ({"allowlist": OBJECTS + ("unexpected",)}, "LAKEHOUSE_BINDING_INVALID"),
            ({"allowlist": OBJECTS[:-1] + (OBJECTS[0],)}, "LAKEHOUSE_BINDING_INVALID"),
            ({"cloud": "AzureCloud"}, "LAKEHOUSE_BINDING_INVALID"),
            ({"host": "synthetic.example.com"}, "LAKEHOUSE_BINDING_INVALID"),
            ({"tenant_id": "not-a-uuid"}, "LAKEHOUSE_BINDING_INVALID"),
        ]
        for change, code in cases:
            with self.subTest(change=change):
                self.denied(code, binding=dataclasses.replace(self.b, **change))
        for field, value in (("database", "OtherDatabase"), ("source_id", "other-source"),
                             ("workspace_id", "55555555-5555-4555-8555-555555555555"),
                             ("lakehouse_id", "55555555-5555-4555-8555-555555555555"),
                             ("subscription_id", "55555555-5555-4555-8555-555555555555"),
                             ("tenant_id", "55555555-5555-4555-8555-555555555555"),
                             ("host", "other.high-datawarehouse.fabric.microsoft.us")):
            with self.subTest(field=field):
                self.denied("LAKEHOUSE_QUALIFICATION_REQUIRED",
                            binding=dataclasses.replace(self.b, **{field: value}))
        self.provider.open_readonly.assert_not_called()

    def test_inventory_visibility_and_database_fail_closed(self):
        cases = [
            ("inventory", tuple((n, "U") for n in OBJECTS[:-1]), "LAKEHOUSE_INVENTORY_INVALID"),
            ("inventory", tuple((n, "U") for n in OBJECTS[:-1]) + (("extra", "U"),), "LAKEHOUSE_INVENTORY_INVALID"),
            ("inventory", tuple((n, "U") for n in OBJECTS[:-1]) + ((OBJECTS[0], "U"),), "LAKEHOUSE_INVENTORY_INVALID"),
            ("inventory", ((OBJECTS[0], "V"),) + metadata()["inventory"][1:], "LAKEHOUSE_OBJECT_KIND_UNSUPPORTED"),
            ("visibility", ((0,),), "LAKEHOUSE_VISIBILITY_UNQUALIFIED"),
            ("visibility", ((None,),), "LAKEHOUSE_VISIBILITY_UNQUALIFIED"),
            ("visibility", (), "LAKEHOUSE_VISIBILITY_UNQUALIFIED"),
            ("database", ((b"other",),), "LAKEHOUSE_DATABASE_MISMATCH"),
        ]
        for name, value, code in cases:
            with self.subTest(name=name, value=value):
                self.data = metadata()
                self.data[name] = value
                self.denied(code)

    def test_snapshot_and_catalog_changes_rejected(self):
        self.verifier.verify_session.side_effect = [self.q, dataclasses.replace(self.q, snapshot_sha256="c" * 64)]
        self.denied("LAKEHOUSE_QUALIFICATION_CHANGED")
        self.assert_cleaned()
        self.session.reset_mock()
        self.verifier.verify_session.side_effect = None
        self.verifier.verify_session.return_value = self.q
        calls = 0

        def unstable(sql, parameters, *, max_rows, timeout_seconds):
            nonlocal calls
            if sql == reader._SQL["indexes"]:
                calls += 1
                if calls == 2:
                    return ((OBJECTS[0], 1, "SyntheticKey", 1, 0, 0, 0, 1),)
            return self.fetch(sql, parameters, max_rows=max_rows, timeout_seconds=timeout_seconds)

        self.session.fetch.side_effect = unstable
        self.denied("LAKEHOUSE_CATALOG_CHANGED")
        self.assert_cleaned()

    def test_session_qualification_before_fetch_and_provenance(self):
        self.verifier.verify_session.return_value = dataclasses.replace(
            self.q, snapshot_consistent=False)
        self.denied("LAKEHOUSE_QUALIFICATION_REQUIRED")
        self.session.fetch.assert_not_called()
        self.assert_cleaned()
        self.session.reset_mock()
        for change in ({"capture_id": "invalid"}, {"captured_at": "2026-02-30T00:00:00Z"},
                       {"captured_at": "2026-12-21T12:34:56+00:00"}):
            with self.subTest(change=change):
                self.provider.reset_mock()
                self.denied("LAKEHOUSE_PROVENANCE_INVALID", **change)
                self.provider.open_readonly.assert_not_called()

    def test_unsupported_columns_and_result_bounds(self):
        base = list(column(OBJECTS[0], 1, "SyntheticA"))
        cases = [
            (3, "xml"), (3, "geography"), (9, 57), (11, 1), (12, 1),
            (13, 1), (14, 1), (15, 1), (16, 1), (5, -2),
        ]
        for index, value in cases:
            with self.subTest(index=index, value=value):
                self.data = metadata()
                row = base.copy()
                row[index] = value
                self.data["columns"] = (tuple(row),) + self.data["columns"][1:]
                with self.assertRaises(reader.LakehouseReaderError):
                    self.capture()
        for rows in ([("not", "tuple")], tuple((OBJECTS[0], "U") for _ in range(15)),
                     (("x" * 513, "U"),)):
            with self.subTest(rows_type=type(rows), length=len(rows)):
                self.data = metadata()
                self.data["inventory"] = rows
                self.denied("LAKEHOUSE_CATALOG_INVALID_OR_OVERFLOW")

    def test_column_and_key_members_must_be_complete_and_ordered(self):
        baseline = metadata()
        cases = [
            ("columns", baseline["columns"][1:], "LAKEHOUSE_COLUMN_INVENTORY_INVALID"),
            ("columns", (column(OBJECTS[0], 2, "SyntheticA"),) + baseline["columns"][1:],
             "LAKEHOUSE_COLUMN_FACET_UNSUPPORTED"),
            ("indexes", ((OBJECTS[0], 1, "SyntheticKey", 1, 0, 0, 0, 1),),
             "LAKEHOUSE_KEY_INVALID"),
            ("indexes", ((OBJECTS[0], 1, "SyntheticKey", 1, 1, 0, 0, 1),),
             "LAKEHOUSE_KEY_UNSUPPORTED"),
            ("indexes", ((OBJECTS[0], 1, "SyntheticKey", 1, 0, 1, 0, 1),),
             "LAKEHOUSE_KEY_UNSUPPORTED"),
        ]
        for name, value, code in cases:
            with self.subTest(name=name, value=value):
                self.data = metadata()
                self.data[name] = value
                self.denied(code)
        self.data = metadata()
        self.data["indexes"] = ((OBJECTS[0], 1, "SyntheticKey", 1, 0, 0, 0, 1),)
        for member in ((OBJECTS[0], 1, 2, "SyntheticA", 0),
                       (OBJECTS[0], 1, 1, "SyntheticA", 1)):
            with self.subTest(member=member):
                self.data["index_columns"] = (member,)
                self.denied("LAKEHOUSE_KEY_UNSUPPORTED")

    def test_composite_keys_and_foreign_key_order(self):
        source, target = OBJECTS[:2]
        self.data["columns"] += (column(source, 2, "SyntheticB"), column(target, 2, "SyntheticB"))
        self.data["indexes"] = ((target, 1, "SyntheticPK", 1, 0, 0, 0, 1),
                                (source, 2, "SyntheticUnique", 0, 0, 0, 0, 2))
        self.data["index_columns"] = ((target, 1, 1, "SyntheticA", 0), (target, 1, 2, "SyntheticB", 0),
                                      (source, 2, 1, "SyntheticB", 0), (source, 2, 2, "SyntheticA", 0))
        self.data["foreign"] = ((source, 3, "SyntheticFK", 0, 0, 1, target, 1),)
        self.data["foreign_columns"] = ((source, 3, 1, "SyntheticB", "SyntheticA"),
                                         (source, 3, 2, "SyntheticA", "SyntheticB"))
        doc = json.loads(self.capture().document)
        _parse_capture(json.dumps(doc).encode())
        objects = {o["object_name"]: o for o in doc["objects"]}
        self.assertEqual(objects[target]["primary_keys"][0]["columns"], ["SyntheticA", "SyntheticB"])
        self.assertEqual(objects[source]["unique_keys"][0]["columns"], ["SyntheticB", "SyntheticA"])
        fk = objects[source]["foreign_keys"][0]
        self.assertEqual(fk["source_columns"], ["SyntheticB", "SyntheticA"])
        self.assertEqual(fk["target_columns"], ["SyntheticA", "SyntheticB"])
        self.assertEqual(fk["target_constraint_ref"], objects[target]["primary_keys"][0]["constraint_ref"])
        self.data["foreign_columns"] = ((source, 3, 1, "SyntheticB", "SyntheticB"),
                                         (source, 3, 2, "SyntheticA", "SyntheticA"))
        self.denied("LAKEHOUSE_FOREIGN_KEY_INVALID")
        for foreign in ((source, 3, "SyntheticFK", 0, 0, 0, target, 1),
                        (source, 3, "SyntheticFK", 0, 0, 1, "Outside", 1),
                        (source, 3, "SyntheticFK", 0, 0, 1, target, 99),
                        (source, 3, "SyntheticFK", 0, 1, 1, target, 1)):
            with self.subTest(foreign=foreign):
                self.data["foreign"] = (foreign,)
                self.denied("LAKEHOUSE_FOREIGN_KEY_UNSUPPORTED")

    def test_provider_errors_are_redacted_and_session_cleanup_is_attempted(self):
        secret = "synthetic-token-and-driver-details"
        self.session.fetch.side_effect = RuntimeError(secret)
        with self.assertRaises(reader.LakehouseReaderError) as caught:
            self.capture()
        self.assertEqual(caught.exception.code, "LAKEHOUSE_CAPTURE_FAILED")
        self.assertNotIn(secret, "".join(traceback.format_exception(caught.exception)))
        self.assert_cleaned()
        self.session.reset_mock()
        self.session.fetch.side_effect = self.fetch
        self.session.rollback.side_effect = RuntimeError(secret)
        error = self.denied("LAKEHOUSE_CLEANUP_FAILED")
        self.assertNotIn(secret, str(error))
        self.assert_cleaned()
        self.provider.open_readonly.side_effect = RuntimeError(secret)
        self.session.reset_mock()
        error = self.denied("LAKEHOUSE_CAPTURE_FAILED")
        self.assertNotIn(secret, "".join(traceback.format_exception(error)))
        self.session.rollback.assert_not_called()
        self.session.close.assert_not_called()

    def test_capture_cleanup_only_failure_is_redacted_and_attempts_both_operations(self):
        secret = "synthetic-rollback-detail"
        self.session.rollback.side_effect = RuntimeError(secret)

        with self.assertRaises(reader.LakehouseReaderError) as caught:
            self.capture()

        self.assertEqual(caught.exception.code, "LAKEHOUSE_CLEANUP_FAILED")
        self.assertIsNone(caught.exception.primary_code)
        self.assertNotIn(secret, "".join(traceback.format_exception(caught.exception)))
        self.assert_cleaned()

    def test_capture_primary_and_cleanup_failure_preserves_safe_primary_code(self):
        primary_detail = "synthetic-primary-driver-detail"
        cleanup_detail = "synthetic-close-detail"
        self.session.fetch.side_effect = RuntimeError(primary_detail)
        self.session.close.side_effect = RuntimeError(cleanup_detail)

        with self.assertRaises(reader.LakehouseReaderError) as caught:
            self.capture()

        self.assertEqual(caught.exception.code, "LAKEHOUSE_CLEANUP_UNCERTAIN")
        self.assertEqual(caught.exception.primary_code, "LAKEHOUSE_CAPTURE_FAILED")
        rendered = "".join(traceback.format_exception(caught.exception))
        self.assertNotIn(primary_detail, rendered)
        self.assertNotIn(cleanup_detail, rendered)
        self.assert_cleaned()


if __name__ == "__main__":
    unittest.main()
