"""Offline retirement rendering only; no SQL execution or live approval proof."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_retirement import RetirementDescriptor, render_retirement


RETIRED = (
    "GroupHistory", "BindingRevision", "ExecutionBinding", "AssignmentRevision",
    "UseCase", "ReleaseSource", "Release", "CalculationRun",
)
PRESERVED = (
    "SourceCatalogArtifact", "SourceCatalogImportReceipt", "DemoRecord",
    "DemoCatalog", "DemoImportReceipt", "DemoExtension", "DemoPublishedCatalog",
    "DemoPublicationEvent", "DemoPublicationExtension",
)
ROUTINES = ("ManagedSaveDraftCore", "ManagedImportDatasetCore", "ManagedInitializeImportCore")
TARGET_DML = re.compile(
    r"\b(?:INSERT(?:\s+INTO)?|UPDATE|DELETE(?:\s+FROM)?|TRUNCATE(?:\s+TABLE)?)"
    r"\s+(?:ontology_i2|\[ontology_i2\])\s*\.", re.IGNORECASE,
)


def executable_sql_text(sql):
    """Lexical source guard, not a SQL engine or general dynamic-SQL analyzer.

    Ignore quoted data (including CHARINDEX's module-text search literal) and
    comments. Direct EXEC/sp_executesql literal arguments are inspected as SQL,
    not discarded as data. Variable-built routine installation is separately
    constrained by the exact descriptor/module hashes in the rendered artifact.
    """
    result = []
    index = 0
    while index < len(sql):
        if sql.startswith("--", index):
            newline = sql.find("\n", index + 2)
            index = len(sql) if newline == -1 else newline + 1
            result.append(" ")
        elif sql.startswith("/*", index):
            depth = 1
            index += 2
            while depth and index < len(sql):
                if sql.startswith("/*", index):
                    depth += 1
                    index += 2
                elif sql.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            if depth:
                raise ValueError("Unterminated SQL comment")
            result.append(" ")
        elif sql[index] == "'":
            prefix = "".join(result)
            direct_execution = re.search(
                r"(?:\bEXEC(?:UTE)?\s+(?:sys\.)?sp_executesql\s+"
                r"|\bEXEC(?:UTE)?\s*\(\s*)N?\s*$", prefix, re.IGNORECASE,
            )
            index += 1
            literal = []
            while index < len(sql):
                if sql.startswith("''", index):
                    literal.append("'")
                    index += 2
                elif sql[index] == "'":
                    index += 1
                    break
                else:
                    literal.append(sql[index])
                    index += 1
            else:
                raise ValueError("Unterminated SQL literal")
            result.append(" ")
            if direct_execution:
                result.append(executable_sql_text("".join(literal)))
                result.append(" ")
        else:
            result.append(sql[index])
            index += 1
    return "".join(result)


def retirement_document():
    # Inventories/approval references are structural test doubles, never
    # claimed to be physical observations, deployment pins or operator approval.
    return {
        "format": "ontology-managed-retirement-v1",
        "transition": "ontology-managed-records-2->ontology-managed-records-3",
        "approved_target_reference": "test-only-target",
        "maintenance_approval_reference": "test-only-maintenance",
        "recovery_approval_reference": "test-only-recovery",
        "external_consumer_retirement_reference": "test-only-consumer-retirement",
        "protected_byte_evidence_reference": "test-only-preserved-custody",
        "v2_schema_sha256": "1" * 64, "v2_dependency_sha256": "2" * 64,
        "v3_schema_sha256": "3" * 64,
        "v2_module_sha256": {name: "4" * 64 for name in ROUTINES},
        "v3_module_sha256": {
            name: "5" * 64 for name in ROUTINES + ("ManagedAssertV3EmptyCore",)
        },
        "preserved_tables": {
            name: {"present": True, "rows": 1, "bytes": 17, "sha256": "a" * 64}
            for name in PRESERVED
        },
    }


def approved_test_pin(document):
    # Independent stdlib serializer for ASCII structural fixture, not a pin
    # extracted from a proposed production artifact or its untrusted fields.
    return hashlib.sha256(json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()


class ManagedRetirementTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.document = retirement_document()
        self.descriptor = RetirementDescriptor.model_validate(self.document)
        self.pin = approved_test_pin(self.document)

    def render(self, descriptor=None, pin=None):
        return render_retirement(
            descriptor=descriptor or self.descriptor,
            approved_descriptor_sha256=pin or self.pin,
        )

    def test_exact_approved_descriptor_is_bound_not_interpolated_and_render_hashes_exact_bytes(self):
        # A quote/comment in an approval reference must remain data, never SQL.
        document = self.document | {"approved_target_reference": "test-only'; DROP TABLE forbidden;--"}
        artifact = self.render(
            RetirementDescriptor.model_validate(document), approved_test_pin(document))
        self.assertNotIn(document["approved_target_reference"], artifact.sql)
        self.assertEqual(len(artifact.parameters), 1)
        self.assertEqual(json.loads(artifact.parameters[0]), document)
        self.assertEqual(artifact.descriptor_sha256, approved_test_pin(document))
        self.assertEqual(artifact.sql_sha256,
                         hashlib.sha256(artifact.sql.encode("utf-8")).hexdigest())
        self.assertNotRegex(artifact.sql, r"__(?:V2|V3|DEPENDENCY|PRESERVED)_")
        self.assertEqual(artifact, self.render(
            RetirementDescriptor.model_validate(document), approved_test_pin(document)))

    def test_changed_descriptor_or_unapproved_pin_refuses_before_loading_sql_template(self):
        changed = self.descriptor.model_copy(update={"v3_schema_sha256": "f" * 64})
        with patch("managed_retirement.Path.read_text",
                   side_effect=AssertionError("unapproved descriptor reached template")):
            for descriptor, pin in ((changed, self.pin), (self.descriptor, "0" * 64)):
                with self.subTest(pin=pin):
                    with self.assertRaises(ManagedError) as caught:
                        self.render(descriptor, pin)
                    self.assertEqual(caught.exception.code, "retirement-approval-mismatch")
                    self.assertEqual(caught.exception.status, 403)

    def test_all_approval_references_are_required_and_plan_cannot_add_modules_or_omit_preserved_tables(self):
        for field in (
            "approved_target_reference", "maintenance_approval_reference",
            "recovery_approval_reference", "external_consumer_retirement_reference",
            "protected_byte_evidence_reference",
        ):
            with self.subTest(field=field):
                with self.assertRaises(ManagedError) as caught:
                    RetirementDescriptor.model_validate(self.document | {field: ""})
                self.assertEqual(caught.exception.code, "retirement-approval-required")
                self.assertEqual(caught.exception.status, 403)
        for field, key in (
            ("v2_module_sha256", ROUTINES[0]), ("v3_module_sha256", "ManagedAssertV3EmptyCore"),
            ("preserved_tables", PRESERVED[0]), ("preserved_tables", PRESERVED[-1]),
        ):
            with self.subTest(field=field, key=key):
                document = deepcopy(self.document)
                del document[field][key]
                with self.assertRaises(ManagedError) as caught:
                    RetirementDescriptor.model_validate(document)
                self.assertEqual(caught.exception.code, "retirement-plan-invalid")
        document = deepcopy(self.document)
        document["v3_module_sha256"]["UnapprovedRoutine"] = "6" * 64
        with self.assertRaises(ManagedError) as caught:
            RetirementDescriptor.model_validate(document)
        self.assertEqual(caught.exception.code, "retirement-plan-invalid")

    def test_rendered_transition_guards_empty_exact_v2_before_ddl_and_rechecks_v3_before_commit(self):
        sql = self.render().sql
        first_drop = sql.index("DROP TABLE ontology_i2.")
        for guard in (
            "managed-retirement-not-exact-v2", "managed-retirement-core-not-empty",
            "managed-retirement-schema-or-dependency-drift", "managed-retirement-module-drift",
            "managed-retirement-dependent-module", "managed-retirement-release-fk-drift",
        ):
            self.assertLess(sql.index(guard), first_drop)
        self.assertLess(sql.index("sp_getapplock"), first_drop)
        self.assertIn("@LockOwner='Transaction'", sql)
        self.assertIn("WITH(TABLOCKX,HOLDLOCK)", sql)
        self.assertEqual(set(re.findall(r"DROP TABLE ontology_i2\.(\w+);", sql)), set(RETIRED))
        final_guard = sql.rindex("EXEC ontology_i2.ManagedAssertV3EmptyCore @initial;")
        self.assertGreater(final_guard, sql.index("managed-retirement-v3-schema-mismatch"))
        self.assertLess(final_guard, sql.index("COMMIT TRANSACTION;"))
        self.assertIn("IF XACT_STATE()<>0 ROLLBACK TRANSACTION;", sql)
        self.assertNotRegex(executable_sql_text(sql), TARGET_DML)
        self.assertNotRegex(sql, r"(?i)\b(?:DROP|ALTER)\s+TABLE\s+ontology_i2\.(?:"
                            + "|".join(PRESERVED) + r")\b")

    def test_null_only_release_calculation_and_no_group_history_constraints_are_retained(self):
        sql = self.render().sql
        for table, field in (
            ("RecordContract", "release_uid"), ("Dataset", "release_uid"),
            ("RecordRevision", "release_uid"), ("RecordSegment", "calculation_uid"),
        ):
            with self.subTest(table=table):
                self.assertRegex(sql, rf"ALTER TABLE ontology_i2\.{table} WITH CHECK ADD "
                                 rf"CONSTRAINT \w+ CHECK\({field} IS NULL\)")
        self.assertIn("CHECK(group_uid IS NULL AND scope_kind IN('record','dataset'))", sql)
        # These checks must be installed before the referenced tables disappear.
        self.assertLess(sql.index("CK_Managed3_NoLocalCalculation"),
                        sql.index("DROP TABLE ontology_i2.CalculationRun"))

    def test_missing_duplicate_or_oversized_source_markers_refuse_rendering(self):
        for template in ("", "__V2_INVENTORY__" * 2, "x" * 1048577):
            with self.subTest(length=len(template)):
                with patch("managed_retirement.Path.read_text", return_value=template):
                    with self.assertRaises(ManagedError) as caught:
                        self.render()
                self.assertEqual(caught.exception.code, "retirement-artifact-invalid")

    def test_no_dml_guard_ignores_module_search_literals_and_comments_but_detects_executable_target_dml(self):
        harmless = (
            "SELECT CHARINDEX(N'    INSERT ontology_i2.FormatRegistry ''quoted''',@definition);\n"
            "-- INSERT INTO ontology_i2.FormatRegistry VALUES(1);\n"
            "/* outer DELETE FROM ontology_i2.Dataset; /* nested UPDATE ontology_i2.Catalog */ */\n"
        )
        self.assertNotRegex(executable_sql_text(harmless), TARGET_DML)
        for statement in (
            "INSERT ontology_i2.FormatRegistry DEFAULT VALUES;",
            "INSERT/* bounded comment */INTO [ontology_i2].[FormatRegistry] DEFAULT VALUES;",
            "UPDATE ontology_i2.Catalog SET head_revision=1;",
            "DELETE FROM ontology_i2.Dataset;",
            "TRUNCATE TABLE ontology_i2.ManagedRecord;",
            "EXEC sys.sp_executesql N'INSERT INTO ontology_i2.FormatRegistry DEFAULT VALUES;';",
            "EXEC(N'DELETE FROM ontology_i2.Dataset;');",
        ):
            with self.subTest(statement=statement):
                self.assertRegex(executable_sql_text(harmless + statement), TARGET_DML)

    def test_no_dml_guard_refuses_unterminated_quoted_text_or_comments(self):
        for sql in ("SELECT N'unclosed", "/* unclosed /* nested */"):
            with self.subTest(sql=sql):
                with self.assertRaises(ValueError):
                    executable_sql_text(sql)


if __name__ == "__main__":
    unittest.main()
