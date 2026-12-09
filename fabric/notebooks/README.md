# Loading the synthetic Bronze starter dataset

1. In the Quartermaster Fabric workspace, import `load_synthetic_bronze.ipynb` using the notebook import action.
2. Attach the intended Lakehouse as the notebook's **default Lakehouse**. Do not select a Warehouse or create a separate Azure SQL database.
3. Run the first code cell. Verify the default Lakehouse in the explorer and inspect the displayed database and tables.
4. Run the dataset-definition cell. It prepares synthetic records in memory without writing.
5. In the final cell, change `CONFIRM_TARGET = False` to `True`, then run that cell.

The notebook creates these Delta tables in the default Spark database/schema:

| Table | Rows |
|---|---|
| `qm_bronze_program` | 3 |
| `qm_bronze_supplier` | 4 |
| `qm_bronze_part` | 8 |
| `qm_bronze_bom` | 12 |
| `qm_bronze_purchase_order` | 10 |

It refuses to start writing if any target table already exists and uses `errorifexists` for each write. Writes are not transactional across tables; inspect any partial results after a failure rather than deleting or overwriting them blindly.

This fixture covers direct supplier-to-part-to-program dependencies, with supplier `DEMO-SUP-001` exposing programs `DEMO-PROG-001` and `DEMO-PROG-002`, but not `DEMO-PROG-003`. Each part has one primary supplier; a false sole-source flag does not mean alternate supplier records are modeled. Supplier tiers are labels only: there are no sub-tier edges or multi-level BOM relationships in this starter dataset. Inventory, schedule buffers, and lifecycle dates are absent. Do not infer a program schedule slip or a time-bounded obsolescence forecast from these records. Risk scores are illustrative inputs, not a scoring model.

Every row is marked synthetic, with dataset version `quartermaster-starter-v1` and fixed as-of date `2026-12-01`. The data is not a current operational snapshot. Silver/Gold transforms, pipelines, maintenance events, and contract documents are not implemented by this notebook. The separate local generator remains a placeholder.

## SQL verification

After the notebook reports all five counts, allow the Lakehouse SQL analytics endpoint to synchronize its metadata. In that endpoint, run the following query (the example assumes tables synchronized into `dbo`; use the actual schema if different):

```sql
SELECT 'program' AS Entity, COUNT(*) AS RowCount FROM dbo.qm_bronze_program
UNION ALL SELECT 'supplier', COUNT(*) FROM dbo.qm_bronze_supplier
UNION ALL SELECT 'part', COUNT(*) FROM dbo.qm_bronze_part
UNION ALL SELECT 'bom', COUNT(*) FROM dbo.qm_bronze_bom
UNION ALL SELECT 'purchase_order', COUNT(*) FROM dbo.qm_bronze_purchase_order;

SELECT DISTINCT s.SupplierId, p.ProgramId, p.Name
FROM dbo.qm_bronze_supplier AS s
JOIN dbo.qm_bronze_part AS part ON part.SupplierId = s.SupplierId
JOIN dbo.qm_bronze_bom AS b ON b.PartNumber = part.PartNumber
JOIN dbo.qm_bronze_program AS p ON p.ProgramId = b.ProgramId
WHERE s.SupplierId = 'DEMO-SUP-001'
ORDER BY p.ProgramId;
```

The second query should return exactly `DEMO-PROG-001` and `DEMO-PROG-002`. These are dependency exposures, not calculated schedule impacts.

## Building Silver and Gold

After Bronze is loaded, import `build_silver_gold.ipynb` into Fabric and attach the **same default Lakehouse**. Run inspection and definitions, verify the target, then set `CONFIRM_TARGET = True` in the final cell and run it. Do not rerun the Bronze loader.

The notebook rejects duplicate IDs, orphan relationships, non-synthetic or mixed snapshots, invalid dates/statuses/quantities, and unsupported multi-level BOM data before writing. It trims text and converts date strings to dates. For this small demo, processing is bounded to 10,000 rows per source table in notebook driver memory; larger datasets need a distributed implementation. All seven outputs are new tables; existing tables block the entire write phase. Partial failures still require inspection because Delta commits are per table.

| Output | Starter rows | Grain |
|---|---|---|
| `qm_silver_program` | 3 | One program |
| `qm_silver_supplier` | 4 | One supplier |
| `qm_silver_part` | 8 | One part and its primary supplier |
| `qm_silver_bom` | 12 | One direct program/part relationship |
| `qm_silver_purchase_order` | 10 | One purchase order |
| `qm_gold_exposure_evidence` | 12 | One BOM relationship, with supplier and source evidence |
| `qm_gold_program_exposure` | 10 | One supplier/program relationship |

### Calculation contract: `direct-dependency-v1`

A program is exposed to a supplier if a direct BOM part names that supplier as its primary supplier. Exposure is independent of PO presence; it does not mean a delivery or schedule impact has occurred. Suppliers with no matching BOM relationships have no Gold exposure rows.

`ExposedPartCount` counts distinct parts per supplier/program. Duplicate program/part BOM relationships are rejected, not silently deduplicated. `SoleSourcePartCount` and `EOLPartCount` count flags/statuses within that set; there is no lifecycle horizon calculation. `EvidenceRowCount` counts supporting BOM records. The Gold evidence preserves supplier, program, part, and BOM IDs, source table names, snapshot date, dataset version, and calculation version.

Open PO count/quantity is aggregated by supplier/part **before** joining BOMs, preventing fanout from multiple orders. `OpenPOEvidenceIds` is a JSON array of contributing PO numbers. Orders with status `Open` at the snapshot are included even if overdue. These orders are not allocated to programs: their quantities repeat where parts serve multiple programs and must not be summed across those programs. BOM quantity is per relationship, not a production demand forecast.

`ScheduleImpactCalculated` is always false. A hypothetical delay is not incorporated into these tables, does not change dependency membership, and must not be presented as an equal program schedule slip. No delay-adjusted PO dates, on-time-delivery scores, or inferred alternate-source availability are calculated.

After SQL metadata synchronization, run:

```sql
SELECT SupplierId, ProgramId, ExposedPartCount, SoleSourcePartCount,
       EOLPartCount, EvidenceRowCount, ScheduleImpactCalculated
FROM dbo.qm_gold_program_exposure
WHERE SupplierId = 'DEMO-SUP-001'
ORDER BY ProgramId;

SELECT SupplierId, ProgramId, PartNumber, BOMId, OpenPOCount,
       OpenPOQuantity, OpenPOEvidenceIds, AsOfDate, CalculationVersion
FROM dbo.qm_gold_exposure_evidence
WHERE SupplierId = 'DEMO-SUP-001'
ORDER BY ProgramId, PartNumber;
```

Use the actual SQL schema if it is not `dbo`. Expect two rows from each query: programs `DEMO-PROG-001` and `DEMO-PROG-002`, with one exposed, sole-source part each. Only the second program has an EOL part. The corresponding BOM IDs are `DEMO-BOM-001` and `DEMO-BOM-005`; each part has one open PO (quantities 90 and 100 respectively). Schedule impact remains uncalculated.

These are shared calculation/evidence tables, not an authorization boundary. The future API must enforce caller-specific program access; SQL access does not automatically inherit Power BI semantic-model security.

Local fixture, transformation, and write-guard tests (no Spark required; Delta writes must still be verified in Fabric):

```bash
python3 -m unittest discover -s fabric/notebooks -p 'test_*.py'
```

## Additive synthetic lifecycle dataset (prepared, not yet deployed)

The existing dependency dataset has lifecycle status but no EOL dates. Do not infer
dates from Active/NRND/EOL. `build_obsolescence.ipynb` adds explicitly invented
dates for the same eight starter parts at snapshot `2026-12-01`, under the separate
dataset version `quartermaster-lifecycle-v1`. These are demo inputs, not manufacturer
notices or a predictive model. Existing Bronze/Silver/Gold dependency tables remain
unchanged.

Import the new notebook into Fabric and attach the **same default Lakehouse**.
Run inspection and definitions first, review the synthetic dates, then set
`CONFIRM_TARGET = True` in the final cell to enable writes. Do not rerun or overwrite
the working dependency notebooks/tables. The new notebook reads `qm_silver_part`
and `qm_silver_bom` only and creates:

| New table | Starter rows | Purpose |
|---|---|---|
| `qm_bronze_part_lifecycle` | 8 | Synthetic lifecycle record ID, part ID, nullable EOL date string, audit |
| `qm_silver_part_lifecycle` | 8 | Validated lifecycle records with typed dates |
| `qm_gold_obsolescence_evidence` | 12 | One direct program/part relationship with EOL and source lineage |

It rejects mixed dependency snapshots/versions, non-synthetic rows, duplicate or
orphan records, status/date conflicts, and non-direct BOMs before any write.
Every part needs a lifecycle record; use a null EOL date for unknown dates, not
an invented substitute. Gold preserves the separate dependency dataset version.
Processing is bounded to 10,000 rows per input in driver memory.
Existing output tables block the entire write phase; per-table writes use
`errorifexists` and are not transactional across tables.

After SQL metadata synchronization, verify using the actual SQL schema:

```sql
SELECT 'lifecycle_bronze' AS Entity, COUNT(*) AS RowCount
FROM dbo.qm_bronze_part_lifecycle
UNION ALL SELECT 'lifecycle_silver', COUNT(*) FROM dbo.qm_silver_part_lifecycle
UNION ALL SELECT 'obsolescence_gold', COUNT(*) FROM dbo.qm_gold_obsolescence_evidence;

SELECT ProgramId, PartNumber, BOMId, EndOfLifeDate, LifecycleRecordId,
       DatasetVersion, DependencyDatasetVersion
FROM dbo.qm_gold_obsolescence_evidence
WHERE ProgramId = 'DEMO-PROG-001' AND AsOfDate = '2026-12-01'
  AND SoleSource = 1
  AND EndOfLifeDate >= '2026-12-01' AND EndOfLifeDate <= '2028-06-01'
ORDER BY EndOfLifeDate, PartNumber;
```

The second query should return only `DEMO-PART-001`, `DEMO-BOM-001`, EOL
`2027-06-01`, lifecycle record `DEMO-LIFE-001`. Widening the horizon to 24 calendar
months (through `2028-12-01`) adds `DEMO-PART-005`, EOL `2028-07-01`.
These checks do not establish hosted-identity access; that identity currently has
only the old Gold-table grant. New grants and cloud changes require separate approval.

### Calculation contract: `sole-source-eol-window-v1`

For an authorized requested program and exact snapshot, include only sole-source
parts whose known EOL dates fall in the **inclusive** interval from the snapshot
through snapshot plus 1..60 calendar months. Month arithmetic clamps to the last
valid day (August 31 plus six months can be February 28 or 29), not 30 days per
month. Earlier EOL dates are reported separately, not counted as upcoming events.
Unknown EOL dates are explicitly reported for sole-source parts. No matching
window dates does not prove no risk; no program/snapshot evidence is reported as
missing snapshot data rather than a clean bill of health.

The tool reads all scoped program evidence (at most 200 rows) before filtering the
date window, so missing dates are not silently discarded by a SQL date predicate.
Source part/BOM/lifecycle IDs and both dataset versions remain traceable.
No alternates, inventory availability, risk score, or schedule impact is inferred.

## Evidence-only supplier risk inputs (prepared, not yet deployed)

Import `build_supplier_risk.ipynb` and attach the existing default Lakehouse.
Run inspection and definitions, verify the target, then set `CONFIRM_TARGET = True`
in the final cell. It reads only `qm_silver_part`, `qm_silver_bom`, and
`qm_silver_purchase_order`, creating **one new table**:
`qm_gold_supplier_risk_evidence` (12 starter rows, one direct program/part BOM
relationship). Existing tables and illustrative supplier scores are untouched.

The notebook preserves part/BOM/PO lineage, exact snapshot, source dataset version,
and new dataset version `quartermaster-risk-indicators-v1`. Open PO IDs and promise
dates are stored in `OpenPOEvidence` JSON before joining dependencies, avoiding PO
fanout. It validates synthetic classification, a single source snapshot/version,
unique identifiers/relationships, typed dates/statuses, references, and direct BOM
level 1. Inputs are bounded to 10,000 rows each; no POs is allowed. Existing output
blocks writing, with `errorifexists` as the final guard.

After SQL metadata synchronization, verify using the actual schema:

```sql
SELECT COUNT(*) AS RowCount FROM dbo.qm_gold_supplier_risk_evidence;

SELECT SupplierId, ProgramId, PartNumber, BOMId, LifecycleStatus, SoleSource,
       OpenPOEvidence, AsOfDate, CalculationVersion, DependencyDatasetVersion
FROM dbo.qm_gold_supplier_risk_evidence
WHERE SupplierId = 'DEMO-SUP-001' AND ProgramId = 'DEMO-PROG-001'
  AND AsOfDate = '2026-12-01';
```

Expect 12 total rows, and one filtered row: `DEMO-PART-001`, `DEMO-BOM-001`,
Active, sole-source, with open PO `DEMO-PO-009` promised `2026-12-29`.
The existing fixture has **no overdue open POs** at this snapshot; do not alter
records merely to manufacture a positive risk indicator.

### Calculation contract: `supplier-risk-indicators-v1`

The API/tool first filters supplier, exact snapshot, and trusted authorized
programs. Indicators are then calculated from that evidence, not from a global
supplier score:

| Indicator | Numerator | Denominator |
|---|---|---|
| Sole-source part share | Distinct parts with `SoleSource = true` | Distinct returned parts |
| Current EOL part share | Distinct parts with `LifecycleStatus = EOL` | Distinct returned parts |
| Overdue open PO share | Distinct open POs with promise date **before** snapshot | Distinct open POs for those parts |

Parts and PO IDs are counted once even when shared across authorized programs.
Conflicting part/PO facts across dependencies fail rather than picking a row.
POs due on the snapshot are not overdue; Delivered POs are excluded, even if they
were delivered late. This is not a historical on-time-delivery measure.
No open POs gives an undefined (null) overdue share, not demonstrated on-time
performance. No matching supplier/snapshot/dependency evidence gives undefined
part shares and an explicit no-evidence status, not zero global risk.

Current EOL status is distinct from the separate future EOL-window tool. A false
sole-source flag does not establish approved alternate-source availability.
POs are supplier/part context, not program allocations; counts cannot be summed
across separate program requests. The tool bounds returned BOM evidence and unique
POs to 200 each, failing closed rather than returning partial indicators.

No composite score, weighting, ranking, causal explanation, or risk threshold is
defined. The illustrative `RiskScore` is never read, used, or explained. Quality,
financial, inventory, and schedule-impact assessments remain unavailable.
