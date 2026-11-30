# Secondaries Portfolio Reporting

This branch extends my original SecCapital take-home solution with a reporting layer for investment teams. The financial models are the same; the additional work focuses on making their outputs easier to review, explore and distribute.

The original assessment took approximately four hours and is preserved at `v1.0.0-assessment`. The reporting work was completed separately, outside that time limit. See the [original assessment README](https://github.com/MPDataSolutions/secondaries-portfolio-data-layer/blob/v1.0.0-assessment/README.md) for the financial methodology, source reconciliation, assumptions and core tests.

## Core assessment

The two required outputs remain `main_marts.fct_fund_nav` (one row per fund and transaction date) and `main_marts.fct_company_nav` (one row per fund, company and reported valuation date). Fund NAV rolls forward the latest valuation using subsequent calls and signed distributions; commitments do not directly change NAV. Company NAV uses Method 1: cumulative commitments as of the valuation date divided by the latest fund size, multiplied by the whole-company valuation. Method 2 was deferred because complete same-date company valuations cannot be independently established.

Both extracts are retained with source metadata. The latest version of each business key wins, while older-only keys are retained pending confirmation of cancellation rules. The second extract adds five fund transactions and 13 company valuations and corrects one fund valuation (Palisade Ridge Capital, 30 September 2021, from 11m to 11.2m). Competing same-day fund valuations are resolved using the highest transaction index, an assumption requiring confirmation. Missing ownership remains null rather than zero.

The original four hours were spent on source discovery, ingestion, financial modelling, reconciliation, testing and documentation; individual task timings were not recorded. The original assessment README linked above contains the detailed assumptions, worked examples, model grains, trust checks and deferred work.

## Portfolio overview

At 31 March 2022, the supplied data gives the following position:

| Metric | Value |
|---|---:|
| Funds | 3 |
| Fund NAV | 98.30m |
| Cumulative commitments | 72.20m |
| Capital called | 1.50m |
| Distributions received | 3.30m |
| Calculated look-through company NAV | 36.65m |
| Latest reported fund-company positions | 13 |

Capital activity covers the supplied history only. No currency was specified in the source data. Fund NAV and look-through company NAV are different measures and are not assumed to reconcile.

![Fund NAV history](docs/images/fund_nav_history.png)

![Company exposure](docs/images/company_exposure.png)

## Getting started

The project runs locally using Python 3.12, DuckDB and dbt. No cloud account or external database is required. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-visualisation.txt
python scripts/ingest.py
dbt build --profiles-dir .
```

On macOS/Linux, use `python3.12 -m venv .venv` and `source .venv/bin/activate` instead of the first two commands. Ingestion must run before dbt on a fresh clone; the local database is generated from the supplied CSVs rather than distributed with the repository.

### Interactive dashboard

```powershell
python -m streamlit run dashboard/app.py
```

Open http://localhost:8501. The dashboard supports a reporting date and fund selection, with views for portfolio overview, fund history, company exposure, capital activity and reporting assurance. Tables can be downloaded as CSVs.

### Exports and charts

```powershell
python scripts/export_outputs.py
python scripts/generate_visualisations.py
```

The exports are written to `outputs/`:

| File | Rows for supplied extracts |
|---|---:|
| `fund_nav.csv` | 21 |
| `company_nav.csv` | 74 |
| `extract_summary.csv` | 5 |
| `historical_restatements.csv` | 1 |
| `data_quality_exceptions.csv` | 2 |

Eight charts are generated in `docs/images/`, covering fund NAV history, allocation, company exposure and history, sector and country exposure, capital activity and historical restatements. Use `--as-of YYYY-MM-DD` to generate charts for an earlier reporting date; this replaces the chart files in the default output directory.

### Quarterly PDF report

```powershell
python scripts/generate_report.py --as-of 2022-03-31
```

The report combines portfolio metrics, charts and data quality findings. It is written to `outputs/reports/`. Omitting the date uses the latest available reporting date.

[Example report — 31 March 2022](outputs/reports/SecCapital_Portfolio_Review_2022-03-31.pdf)

## Reporting design

The dbt marts remain the source of financial calculations. I kept the reporting queries in `reporting/queries.py` so that the dashboard and chart generator use consistent date cutoffs, snapshot selection and exposure definitions. The PDF report reuses these reporting components rather than implementing a separate financial model.

```mermaid
flowchart LR
    A[Quarterly CSVs] --> B[Python ingestion]
    B --> C[DuckDB and dbt]
    C --> D[Financial marts and audit models]
    D --> E[CSV exports]
    D --> F[Shared reporting queries]
    F --> G[Dashboard]
    F --> H[Charts]
    G -. Shared data access .-> I[PDF report]
    H --> I
```

See [architecture notes](docs/architecture.md) for the underlying data pipeline and modelling decisions.

### Reporting dates and limitations

A fund snapshot uses its latest NAV observation on or before the selected date. A company snapshot uses all reported holdings on the latest company valuation date for each fund. This avoids carrying individual holdings forward independently, but assumes the reported snapshot is complete. Different funds may have different observation dates.

Historical reports use the latest reconciled data, including subsequent corrections. They do not reconstruct what was known at the historical reporting date.

Exposure totals exclude unresolved calculations. Two historical company valuations lack commitment history and remain null rather than being treated as zero. All 13 positions in the latest snapshot have calculated exposure. Country exposure uses the supplied company location, not revenue geography. These reports are not a substitute for provider reconciliation or business approval.

## Testing and CI

```powershell
dbt build --profiles-dir .
python -m unittest discover -s reporting/tests -v
python -m unittest discover -s dashboard/tests -v
dbt docs generate --profiles-dir .
```

The project contains 88 dbt data tests, five dbt unit tests, eight reporting integration tests and two dashboard tests. The expected dbt warning relates to the two historical company valuations with missing ownership history.

The reporting tests check snapshot grain, date cutoffs, latest-observation selection, capital activity reconciliation and the treatment of unresolved NAV. Dashboard tests cover application loading and empty fund selection.

In a fresh Windows clone, I verified the five exports, eight charts, all eight reporting tests, both dashboard tests, current and historical PDF generation, and dbt catalog generation. The dashboard tests also passed after replacing deprecated Streamlit layout parameters.

The [GitHub Actions workflow](.github/workflows/ci.yml) installs dependencies, ingests the extracts, builds and tests the models, runs the reporting and dashboard tests, generates the reporting outputs and retains dbt validation artifacts. PDF generation is a smoke check, not an independent financial reconciliation.

## Further work

For production use I would first confirm source identifiers, snapshot completeness, correction semantics, currency and rounding rules with the business. I would then move ingestion and transformation into an orchestrated warehouse environment, introduce incremental processing for affected fund histories and add publication controls. The current implementation is a local proof of concept, not a deployed production reporting service.

I used ChatGPT to assist with SQL and Python implementation, test development, reporting components and documentation. I reviewed the outputs and ran the validation commands locally.
