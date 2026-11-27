# Secondaries Portfolio Data Layer

A local, reproducible proof of concept for SecCapital's fund NAV and look-through company NAV reporting, replacing manual spreadsheet calculations with tested, traceable data transformations.

## 1. Summary

The solution ingests both quarterly CSV deliveries, standardises the data, reconciles overlapping records and historical corrections, and publishes two financial reporting tables. It also exposes audit tables so that changes between deliveries are visible rather than silently overwritten.

  Outcome                                                                                   Result
  ----------------------------------------------------- ------------------------------------------
  Raw source records                                                                           184
  Fund NAV observations                                                                         21
  Company NAV observations                                                                      74
  Calculated company NAV observations                                                           72
  Company observations with missing ownership history                                            2
  dbt models                                                                                    15
  Data tests / synthetic unit tests                                                         88 / 5
  Clean build                                             107 passed, 1 expected warning, 0 errors

The two unresolved company observations are retained with null look-through NAV and an explicit calculation status. They are not silently excluded or treated as zero exposure.

## 2. Running the solution

Python 3.12 was used for development and validation. Git is needed to clone the repository. No external database, credentials, cloud account or paid service is required to execute the pipeline. Internet access is needed to install Python dependencies if they are not already available locally.

From the repository root, on Windows PowerShell:

``` powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/ingest.py
dbt build --profiles-dir .
```

On macOS/Linux, use `python3.12 -m venv .venv` and `source .venv/bin/activate` instead of the first two commands. The remaining commands are the same. The clean-clone validation was performed on Windows; other platforms were not independently tested.

The ingestion script creates `portfolio.duckdb` in the repository root. The supplied `profiles.yml` configures the local database; run dbt commands from the repository root. Raw files are already included under `data/raw/`.

Expected build summary:

``` text
PASS=107 WARN=1 ERROR=0 SKIP=0 TOTAL=108
```

The warning is expected for the two company observations with missing commitment history. Other warnings or failures should be investigated rather than assumed acceptable.

### Query the outputs

``` sh
dbt show --select fct_fund_nav --limit 100 --profiles-dir .
dbt show --select fct_company_nav --limit 100 --profiles-dir .
dbt show --select audit_extract_summary --limit 20 --profiles-dir .
```

The persisted reporting tables are `main_marts.fct_fund_nav` and `main_marts.fct_company_nav`. They can also be queried directly with DuckDB, for example:

``` sh
python -c "import duckdb; duckdb.connect('portfolio.duckdb', read_only=True).sql('select fund_name, nav_date, fund_nav from main_marts.fct_fund_nav order by fund_name, nav_date').show()"
```

To explore model documentation and lineage:

``` sh
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir .
```

Open http://localhost:8080 and press Ctrl+C to stop the server. Documentation generation and serving were verified in the clean environment; the server emitted two icon-request 404s and a KeyboardInterrupt traceback on shutdown, neither of which affected the financial build.

## 3. Architecture and technology choices

``` mermaid
flowchart TD
    A[Quarterly CSV extracts] --> B[Python ingestion]
    B --> C[DuckDB raw tables]
    C --> D[dbt staging views]
    D --> E[Reconciled transactions and fund reference]
    E --> F[Daily fund activity]
    F --> G[Fund NAV mart]
    F --> H[Effective-dated ownership]
    E --> H
    E --> I[Company NAV mart]
    H --> I
    D --> J[Audit tables]
    E --> J
```

DuckDB was selected over a hosted warehouse because the exercise explicitly requires a self-contained solution. It supports analytical SQL, window functions and temporal joins without provisioning infrastructure. dbt provides dependency management, modular SQL, documentation and testing. Python is used only for ingestion and orchestration of the raw load; financial logic remains in SQL, where it is inspectable by analysts and engineers.

The layers separate source preservation, standardisation, business logic and consumption. Staging and intermediate models are views; marts and audit models are materialised tables. This is a deliberate simplicity-first choice for the supplied volume, not a proposed physical design for an enterprise warehouse.

## 4. Data model

  ----------------------------------------------------------------------------------------------------------------
  Model                                 Grain / responsibility
  ------------------------------------- --------------------------------------------------------------------------
  `stg_fund_transactions`               One fund source record per extract; typed and standardised

  `stg_company_valuations`              One company source record per extract; typed and standardised

  `int_fund_transactions_reconciled`    One latest record per fund transaction business key

  `int_company_valuations_reconciled`   One latest record per company valuation business key

  `int_fund_transactions_resolved`      Reconciled fund transactions with competing same-day valuations resolved

  `int_fund_reference`                  One fund, with latest available fund size

  `int_fund_daily_activity`             One fund and transaction date

  `int_fund_ownership_history`          One fund and effective commitment-change date

  `fct_fund_nav`                        One fund and NAV date

  `fct_company_nav`                     One fund, company and reported valuation date

  `audit_fund_transaction_changes`      Historical changes to a fund transaction key

  `audit_fund_extract_comparison`       Fund transaction key across the latest two extracts

  `audit_company_extract_comparison`    Company valuation key across the latest two extracts

  `audit_extract_summary`               Dataset and change classification

  `audit_superseded_fund_valuations`    Superseded competing fund valuation and selected replacement
  ----------------------------------------------------------------------------------------------------------------

Fund transaction identity is `(fund_name, transaction_type, transaction_date, transaction_index)`. Company identity adds `company_name`. These are inferred natural keys, not guaranteed source-system identifiers. Including the fund prevents a company held through multiple funds from being incorrectly collapsed. Transaction indices are decimals, not integers, to preserve fractional indices.

Raw ingestion preserves both deliveries, attaches source extract, extract date and relative source file, and loads the two raw tables transactionally. Expected columns are explicit. Staging trims text, converts empty strings to null, parses dates and decimal amounts, and normalises USA / United States. Nullable descriptive attributes remain nullable rather than being invented. Invalid required typed values are surfaced by tests.

## 5. Historical reconciliation

The second delivery overlaps the first. Appending it directly would double-count repeated commitments and cash flows. Instead, records are ranked by extract date within their business key; the latest version wins. A key absent from the newer extract is retained until deletion semantics can be confirmed. This avoids assuming absence means cancellation.

  -----------------------------------------------------------------------------------
  Dataset     First delivery   Second delivery    Unchanged          New    Corrected
  --------- ---------------- ----------------- ------------ ------------ ------------
  Fund                    22                27           21            5            1

  Company                 61                74           61           13            0
  -----------------------------------------------------------------------------------

There were no missing keys in the supplied second delivery. The comparison macro classifies keys as new, unchanged, corrected or missing; categories with no records need not appear in the summary.

The historical Palisade Ridge Capital valuation on 30 September 2021 changed from 11,000,000 to 11,200,000. The newer value is selected and the 200,000 restatement remains visible in the audit layer. A full rebuild propagates the correction through subsequent dependent calculations.

Multiple fund valuations on the same date with different transaction indices are treated as competing versions, with the highest index selected. This is an inferred rule consistent with the brief's worked examples, not a documented source contract. Three competing valuation records are superseded in the supplied data. Calls, distributions and commitments are not deduplicated by date alone: distinct indices can represent distinct transactions. Superseded valuations remain inspectable in the audit table.

## 6. Fund NAV methodology

The fund mart includes every distinct fund transaction date, including commitment-only dates. Daily activity aggregates signed cash flows and separates commitments from valuations.

``` text
Fund NAV = latest reported valuation
           + subsequent capital calls
           + subsequent signed distributions
```

Commitments do not directly change NAV. A reported valuation resets NAV. Window functions identify valuation periods and accumulate subsequent net cash flows within each period. This avoids procedural row-by-row calculations.

Where no valuation has yet been reported, the proof of concept assumes a zero opening position and rolls forward observed cash flows, marking the result `cash_flow_only`. If a valuation and cash flow occur on the same date, the valuation is assumed to represent the closing position and supersedes that day's cash flows. Both conventions require business confirmation before production use.

The mart exposes the valuation anchor, cumulative commitments, daily cash flows, calculation method and daily source extract metadata. The latter describes that day's inputs, not complete transitive lineage for all historical inputs.

### Worked example: Palisade Ridge Capital

  Date         Event                       Fund NAV
  ------------ ----------------------- ------------
  2021-06-30   Reported valuation         9,800,000
  2021-07-15   Call +1,000,000           10,800,000
  2021-08-11   Distribution -300,000     10,500,000
  2021-09-30   Restated valuation        11,200,000

These results were manually checked against the exercise's worked example.

## 7. Look-through company NAV methodology

I selected Method 1 (commitment-based ownership):

``` text
Ownership on date = cumulative commitments on or before date / latest fund size
Look-through NAV = reported whole-company valuation × ownership on date
```

This method does not require a complete set of company valuations or a coincident fund NAV. Method 2, based on fund NAV divided by the sum of same-date company valuations, is not implemented because completeness of the underlying company set is not independently established and the brief permits choosing one method. The two measures should not be assumed interchangeable.

Commitments are accumulated at their effective dates. An ASOF LEFT JOIN selects the most recent ownership observation on or before each company valuation date, preventing future commitments from leaking into historical calculations. The denominator is the latest available fund size per fund, as described in the brief, not a historical fund-size series. Its extract date is exposed. Conflicting fund sizes within the latest fund delivery cause the fund reference uniqueness check to fail rather than being resolved arbitrarily.

For Brightridge Technologies, held by Palisade Ridge Capital on 31 December 2020:

``` text
9,700,000 / 970,000,000 = 0.01 (1%)
150,000,000 × 0.01 = 1,500,000
```

The mart result was checked against this worked example. Ownership is stored as a fraction, not a percentage multiplied by 100. Monetary outputs use two decimal places; ownership retains twelve decimal places. DuckDB decimal division uses floating-point arithmetic internally, so rounding and precision policy would need further validation for production financial reporting.

### Missing and ambiguous data

Ironbrook's Solstice Foods and Other Assets observations on 30 June 2020 precede its first recorded commitment on 31 December 2020. Their company valuations are 66,000,000 and 4,000,000 respectively. No ownership is inferred retrospectively. Both rows remain in the mart with null look-through NAV and `missing_commitment_history` status. This is the reason for the expected build warning.

An absent commitment history is treated as unknown rather than zero. The current ownership history excludes zero-net commitment dates, so explicit zero commitments cannot always be distinguished from missing history. Out-of-range ownership is flagged and warned about; a numerical NAV can still be produced for such a row. A production publication layer should quarantine invalid positions. Other Assets is retained as a reported holding, including missing descriptive metadata. Currency and conversion rules are not supplied, so amounts are used as provided without assigning a currency or applying FX.

## 8. Testing and trust

The build executes 88 data tests and five synthetic unit tests. Data tests cover source metadata, required fields, accepted transaction types, signs, positive fund sizes, row preservation, composite uniqueness, latest-version selection, single valuations per date, mart grain and date coverage, NAV resets and movements, temporal ownership matching, and calculation consistency. Warnings identify unresolved company NAV, negative fund NAV, out-of-range ownership and transactions dated after their extract.

Synthetic tests cover:

-   Fund NAV roll-forward, commitments, valuation resets, same-day activity and zero valuations.
-   Latest-extract reconciliation, new keys and retention of older-only keys.
-   Fractional transaction-index precedence and preservation of distinct cash flows.
-   Cumulative effective-dated ownership.
-   Company NAV before, on and after ownership effective dates, including the same company held by different funds.

Permanent tests are not tied to named records in the supplied dataset. The brief's named examples are separate manual acceptance checks. Formula consistency tests are useful invariants, not independent proof of the financial methodology; the synthetic expected outputs and manual checks complement them.

The final implementation was built from a fresh remote clone and independent Python environment: 107 resources passed, one expected warning and no errors or skips. Documentation generation was also verified. This establishes local reproducibility, not production readiness or a performance benchmark.

Before publishing financial numbers, I would additionally reconcile source control totals with the provider, confirm identifiers and correction semantics, obtain agreement on opening balances and same-day cut-offs, investigate missing ownership, validate currency and rounding policy, and obtain business sign-off on the ownership methodology. A successful build does not replace these controls.

## 9. Enterprise scalability and production considerations

The current full-rebuild strategy is appropriate for 184 raw records and makes historical corrections straightforward to reproduce. I would not assume the same execution or testing strategy is appropriate for an enterprise-scale portfolio platform.

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Current approach                                       Production alternative
  ------------------------------------------------------ ----------------------------------------------------------------------------------------------------------------------------------
  Full scans and composite-key uniqueness aggregations   Validate incoming batches and changed keys against persisted state; schedule periodic global checks

  Full raw-to-staging row count comparisons              Ingestion manifests, batch control totals and partition-level reconciliation

  Latest-version tests joining complete histories        Validate affected keys and use persisted reconciliation state

  Full valuation and mart-grain checks                   Scope routine checks to impacted funds and date ranges, with periodic full checks

  Full rebuild of financial marts                        Incremental recomputation from the earliest affected date per fund, respecting subsequent valuation resets and ownership changes

  Fixed extract directories and dates                    Automated discovery, immutable landing storage, manifests and schema-drift detection

  Natural name-based identifiers                         Stable source identifiers and governed master data

  Latest-two-delivery audit                              Persistent change ledger with ingestion timestamps and explicit cancellation semantics

  Local DuckDB                                           Managed warehouse such as Snowflake, with appropriate access controls, orchestration, monitoring and workload sizing
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

Historical corrections cannot be handled safely by processing only the newest quarter. A changed valuation or cash flow can affect subsequent NAV observations; a changed commitment can affect all subsequent ownership calculations; a revised latest fund size can affect the entire fund's company history. Incremental processing must identify these dependencies explicitly.

I would separate fast CI checks and synthetic tests from batch-scoped ingestion checks and periodic full-history controls. Merely tagging tests does not make them incremental: their SQL must be scoped appropriately. Financial integrity controls should not be removed solely to reduce compute cost. Representative data volumes and query profiles would determine the final physical design and test cadence. No enterprise-scale performance benchmark was conducted.

## 10. AI usage and verification

AI was used as a development productivity tool to streamline implementation, refine SQL and Python, review edge cases and improve documentation. The resulting solution was validated against the assessment requirements, supplied financial examples, automated tests and a clean-environment build.

All modelling assumptions, architectural trade-offs and known limitations are documented.

## 11. Time spent and scope

Approximately four hours were spent on the exercise, including discovery, implementation, testing, troubleshooting, clean-environment validation and documentation. The effort prioritised the two required financial outputs, historical correction handling and confidence in the results. A precise per-task time log was not maintained.

I deliberately deferred a second ownership methodology, production orchestration, automated delivery discovery, incremental materialisations, stable master-data identifiers, comprehensive schema-drift handling, enterprise performance benchmarking and a reporting dashboard. The two queryable marts and audit tables are the deliverables; no external reporting service is needed. These choices keep the solution within the proof-of-concept scope rather than presenting unfinished production features as complete.
