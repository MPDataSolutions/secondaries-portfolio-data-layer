# Secondaries Portfolio Data Layer

This is my solution to the SecCapital take-home exercise. It calculates fund NAV and look-through company NAV from the two quarterly extracts, taking account of historical corrections and retaining an audit trail.

The original four-hour assessment is preserved at `v1.0.0-assessment`. I developed the optional reporting features separately on `feature/reporting-enhancements`.

## Results

| Metric | Result |
|---|---:|
| Raw source records | 184 |
| Fund NAV observations | 21 |
| Company NAV observations | 74 |
| Calculated company NAV observations | 72 |
| Missing ownership history | 2 |
| dbt models | 15 |
| Data tests | 88 |
| Synthetic unit tests | 5 |
| Clean build | 107 passed, 1 expected warning, 0 errors |

The two unresolved company observations are retained with null look-through NAV and an explicit calculation status.

## Running the project

Python 3.12 was used for development and testing. No external database, cloud account, database credentials or paid service is required. Internet access is required to install dependencies if they are not already available.

From the repository root (Windows PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/ingest.py
dbt build --profiles-dir .
```

On macOS/Linux, use `python3.12 -m venv .venv` and `source .venv/bin/activate` instead of the first two commands. The clean build was tested on Windows.

The supplied CSVs are in `data/raw/`. Ingestion creates `portfolio.duckdb` in the repository root. The dbt profile is included in the repository.

Expected build summary:

```text
PASS=107 WARN=1 ERROR=0 SKIP=0 TOTAL=108
```

The warning relates to missing commitment history for two Ironbrook company valuations.

### Querying the outputs

```bash
dbt show --select fct_fund_nav --limit 100 --profiles-dir .
dbt show --select fct_company_nav --limit 100 --profiles-dir .
dbt show --select audit_extract_summary --limit 20 --profiles-dir .
```

The reporting tables are `main_marts.fct_fund_nav` and `main_marts.fct_company_nav`. They can also be queried directly:

```bash
python -c "import duckdb; duckdb.connect('portfolio.duckdb', read_only=True).sql('select fund_name, nav_date, fund_nav from main_marts.fct_fund_nav order by fund_name, nav_date').show()"
```

For model documentation and lineage:

```bash
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir .
```

Open http://localhost:8080. Press Ctrl+C to stop the server.

## Architecture

```mermaid
flowchart TD
    A[Quarterly CSV extracts] --> B[Python ingestion]
    B --> C[DuckDB raw tables]
    C --> D[dbt staging views]
    D --> E[Reconciliation and fund reference]
    E --> F[Daily fund activity]
    F --> G[Fund NAV mart]
    F --> H[Effective-dated ownership]
    E --> H
    E --> I[Company NAV mart]
    H --> I
    D --> J[Audit tables]
    E --> J
```

I chose DuckDB to meet the self-contained execution requirement without provisioning a warehouse. dbt provides modular SQL, dependency management, testing and lineage. Python handles raw ingestion; financial transformations remain in SQL.

Staging and intermediate models are views. Marts and audit models are materialised tables. Views are sufficient for the supplied data volumes; physical materialisation would be revisited for larger workloads.

## Data model

| Model | Grain / responsibility |
|---|---|
| `stg_fund_transactions` | Fund source record per extract; typing and standardisation |
| `stg_company_valuations` | Company source record per extract; typing and standardisation |
| `int_fund_transactions_reconciled` | Latest record per fund transaction key |
| `int_company_valuations_reconciled` | Latest record per company valuation key |
| `int_fund_transactions_resolved` | Reconciled transactions with competing valuations resolved |
| `int_fund_reference` | Fund; latest available fund size |
| `int_fund_daily_activity` | Fund and transaction date |
| `int_fund_ownership_history` | Fund and effective commitment-change date |
| `fct_fund_nav` | Fund and NAV date |
| `fct_company_nav` | Fund, company and reported valuation date |
| `audit_fund_transaction_changes` | Historical changes to a fund transaction key |
| `audit_fund_extract_comparison` | Fund transaction key across latest two extracts |
| `audit_company_extract_comparison` | Company valuation key across latest two extracts |
| `audit_extract_summary` | Dataset and change classification |
| `audit_superseded_fund_valuations` | Superseded valuation and selected replacement |

Fund transaction key: `(fund_name, transaction_type, transaction_date, transaction_index)`. The company key also includes `company_name`, preserving separate exposures where a company is held through multiple funds. These are inferred natural keys; stable source identifiers would be preferable. Transaction indices are stored as decimals to preserve fractional values.

Raw ingestion preserves both deliveries and attaches extract date, extract name and source file. Loads are transactional with explicit expected columns. Staging standardises dates, numeric types, whitespace, empty strings and country labels (USA / United States). Invalid required values fail tests; missing descriptive attributes remain null.

## Historical reconciliation

The second extract overlaps the first. Appending both without reconciliation would double-count transactions. Records are ranked by extract date within their business key and the latest version is selected. Older-only keys are retained because absence from a delivery does not establish cancellation.

| Dataset | First extract | Second extract | Unchanged | New | Corrected |
|---|---:|---:|---:|---:|---:|
| Fund | 22 | 27 | 21 | 5 | 1 |
| Company | 61 | 74 | 61 | 13 | 0 |

No keys were missing from the second delivery. The audit models classify records as new, unchanged, corrected or missing.

Palisade Ridge Capital's 30 September 2021 valuation was revised from 11,000,000 to 11,200,000. The latest amount is used in the NAV calculation and the 200,000 restatement is recorded in the audit layer.

Where multiple fund valuations exist on the same date, the highest transaction index is selected. This is an assumption consistent with the worked examples, rather than a confirmed source-system rule. Three competing valuations are superseded and retained in the audit model. Distinct calls, distributions and commitments are not collapsed by date alone.

## Fund NAV

NAV is calculated at every fund transaction date, including commitment-only dates:

```text
Fund NAV = latest valuation + subsequent calls + subsequent signed distributions
```

Commitments do not directly affect NAV. Window functions identify valuation periods and accumulate cash flows within each period. A new valuation resets the position.

Two POC decisions are required where the brief does not specify behaviour:

- Before the first valuation, assume a zero opening balance and roll forward observed cash flows (`cash_flow_only`).
- If a valuation and cash flow occur on the same date, assume the reported valuation excludes that day's capital calls and distributions. These cash movements are therefore applied to the reported valuation when calculating closing NAV. This is a documented assumption because the source does not provide intraday transaction ordering or valuation cut-off information.

Both should be confirmed with the business before production use. Same-day calls and distributions are included in the valuation-period NAV, while commitment-only dates do not change NAV. The mart exposes valuation anchors, cash flows, cumulative commitments, calculation method and daily source metadata. Daily source metadata does not represent complete historical lineage.

### Palisade Ridge Capital: acceptance check

| Date | Event | Fund NAV |
|---|---|---:|
| 2021-06-30 | Valuation | 9,800,000 |
| 2021-07-15 | Call +1,000,000 | 10,800,000 |
| 2021-08-11 | Distribution -300,000 | 10,500,000 |
| 2021-09-30 | Restated valuation | 11,200,000 |

All four values match the brief's worked example.

## Look-through company NAV

I selected Method 1, commitment-based ownership:

```text
Ownership = cumulative commitments on or before valuation date / latest fund size
Look-through NAV = whole-company valuation × ownership
```

Method 2 requires both a fund NAV and a complete set of company valuations on the same date. Completeness cannot be independently established from the supplied files, so I did not implement it. The two methods are not necessarily equivalent.

An `ASOF LEFT JOIN` matches each company valuation to the latest ownership observation on or before its valuation date. This prevents future commitments from affecting earlier valuations. The latest available fund size is used across the fund's history, as specified in the brief. Its source extract date is retained. Conflicting sizes within a fund's latest delivery fail the fund-reference uniqueness test.

For Brightridge Technologies, held by Palisade Ridge Capital on 31 December 2020:

```text
9,700,000 / 970,000,000 = 1%
150,000,000 × 1% = 1,500,000
```

The mart matches this worked example. Ownership is stored as a fraction to 12 decimal places and monetary outputs to two decimal places. DuckDB uses floating-point arithmetic for decimal division; rounding policy and precision would need further validation for production reporting.

### Data quality and assumptions

| Finding | Treatment |
|---|---|
| Ironbrook: Solstice Foods (66m) and Other Assets (4m) on 30 June 2020 precede the first recorded commitment on 31 December 2020 | Retain both rows with null NAV and `missing_commitment_history`; do not infer ownership retrospectively |
| Missing descriptive attributes on Other Assets | Retain the holding and nullable metadata |
| Zero-net commitment dates | Excluded from ownership history; explicit zero commitments may be indistinguishable from missing history |
| Ownership outside 0–100% | Flag and warn; numerical NAV may still be calculated. Quarantine before production publication |
| Currency and FX rules not supplied | Use amounts as provided without assigning currency or applying conversion |

## Testing and validation

The 88 data tests cover required fields, transaction types and signs, positive fund sizes, row preservation, composite-key uniqueness, latest-version selection, valuation uniqueness, mart grain and coverage, NAV resets and movements, temporal ownership matching and calculation consistency. Warnings cover unresolved company NAV, negative NAV, out-of-range ownership and dates beyond the extract period.

Five synthetic unit tests exercise:

- Fund NAV roll-forward, commitments, valuation resets, same-day activity and zero valuations.
- Historical reconciliation, including corrected, new and older-only records.
- Fractional transaction-index precedence and preservation of distinct cash flows.
- Cumulative effective-dated ownership.
- Company NAV before, on and after ownership effective dates, including a company held by different funds.

Permanent tests are not tied to named source records. The brief's worked examples were checked separately against the marts. Formula consistency tests are supplemented by synthetic expected results rather than relied on as independent proof of financial correctness.

A fresh remote clone and independent Python environment successfully executed the pipeline: 107 passes, one expected warning, no errors or skips. Documentation generation was also verified.

Before publishing financial results, I would reconcile provider control totals, confirm source keys and correction semantics, resolve missing ownership, agree valuation cut-offs and opening balances, validate currency and rounding policy, and obtain business sign-off on the ownership methodology.

## Moving to production

A full rebuild is appropriate for 184 raw records and simplifies historical restatements. Some of the current tests and transformations would be expensive to execute on every load at enterprise scale.

| Current approach | Production alternative |
|---|---|
| Full-history composite uniqueness checks | Validate incoming and changed keys against persisted state; run periodic global checks |
| Full raw-to-staging row counts | Batch manifests, control totals and partition-level reconciliation |
| Latest-version checks over complete histories | Scope checks to affected keys and maintain reconciliation state |
| Full valuation and mart-grain checks | Validate impacted funds and dates, with periodic full-history controls |
| Full mart rebuilds | Incrementally recompute affected fund histories |
| Fixed extract directories and dates | Automated discovery, immutable landing storage and schema-drift detection |
| Name-based keys | Stable identifiers and governed master data |
| Latest-two-extract comparison | Persistent change ledger with explicit cancellation semantics |
| Local DuckDB | Snowflake or equivalent managed warehouse, with orchestration, access controls and monitoring |

Incremental processing must account for historical dependencies, not just the newest quarter. A corrected valuation or cash flow can affect NAV until the next valuation reset. A corrected commitment can affect all subsequent ownership calculations, while a revised fund size can affect the entire company history for that fund.

I would separate fast CI and synthetic tests from batch-scoped controls and scheduled full-history checks. Tagging tests alone does not make them incremental; the underlying queries must be scoped to affected data. Financial controls should not be removed solely to reduce compute cost.

For a Snowflake implementation, I would adapt the temporal join and review materialisations, query profiles and warehouse sizing using representative volumes. Enterprise performance has not been benchmarked.

## AI usage

I used ChatGPT to streamline implementation, including drafting and refining SQL and Python, reviewing edge cases, developing tests and improving documentation. I validated the resulting solution against the brief, the supplied financial examples, automated tests and a clean-environment build.

## Time spent and deferred work

Approximately four hours in total. I started by reading the brief and profiling the extracts, then focused on ingestion, reconciliation and the two NAV models. I used the remaining time for financial acceptance checks, automated tests, a clean build and documentation. I did not record timings for individual tasks.

I deferred the second ownership methodology, production orchestration, automated extract discovery, incremental processing, master-data management, comprehensive schema-drift handling, performance benchmarking and a reporting dashboard. These would be considered once the business rules and production requirements are agreed.
