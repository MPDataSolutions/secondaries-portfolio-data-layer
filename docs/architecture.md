# Solution architecture

The SecCapital portfolio data layer separates ingestion, historical reconciliation, financial modelling, data assurance and business consumption. DuckDB and dbt provide a self-contained analytical platform without external accounts or paid infrastructure.

The core financial models belong to the original assessment (`v1.0.0-assessment`). CI, reporting exports, visualisations, the dashboard and PDF reporting are subsequent enhancements on `feature/reporting-enhancements`.

## End-to-end architecture

```mermaid
flowchart TD
    subgraph Sources[Source extracts]
        F[Fund transactions CSV]
        C[Company valuations CSV]
    end
    subgraph Ingestion[Ingestion]
        P[Python ingestion]
        R[(DuckDB raw tables)]
    end
    subgraph Transformation[dbt transformation]
        S[Typed staging models]
        I[Historical reconciliation]
        N[Financial calculations]
        M[(Financial marts)]
        A[(Audit models)]
    end
    subgraph Consumption[Business consumption]
        E[Financial CSV exports]
        V[Investment visualisations]
        D[Interactive portfolio dashboard]
        Q[Quarterly PDF investment report]
    end
    F --> P
    C --> P
    P --> R --> S --> I --> N --> M
    S --> A
    I --> A
    M --> E
    M --> V
    M --> D
    M --> Q
    A --> E
    A --> V
    A --> D
    A --> Q
    V --> Q
    CI[GitHub Actions CI] -.-> P
    CI -.-> S
    CI -.-> N
    CI -.-> A
    CI -.-> E
    CI -.-> V
    CI -.-> D
    CI -.-> Q
```

## Layer responsibilities

| Layer | Responsibility |
| --- | --- |
| Source extracts | Quarterly fund transactions and company valuations. |
| Raw | Preserve source records and extract provenance. |
| Staging | Standardise text, dates, numeric types and country labels. |
| Intermediate | Reconcile extracts, resolve competing valuations, establish fund reference data and calculate daily activity and ownership history. |
| Marts | Deliver fund NAV and look-through company NAV at explicit financial grains. |
| Audit | Expose extract differences, historical corrections and superseded valuations. |
| Consumption | Present financial outputs through CSV exports, charts, a dashboard and quarterly PDF reports. |
| CI | Automate build, testing and reporting validation. |

## Financial model lineage

The following diagrams describe the logical financial dependencies. Generated dbt documentation is the authoritative source for exact model-level dependencies.

### Fund NAV

```mermaid
flowchart LR
    A[Raw fund transactions] --> B[stg_fund_transactions]
    B --> C[int_fund_transactions_reconciled]
    C --> D[int_fund_transactions_resolved]
    D --> E[int_fund_daily_activity]
    E --> F[fct_fund_nav]
```

**Grain:** one row per fund and transaction date.

A reported valuation resets the NAV position. Subsequent capital calls increase NAV and distributions decrease it. Commitments do not directly change NAV. Before the first reported valuation, NAV is calculated from available cash flows using a zero opening balance. Same-day reported valuations are assumed to incorporate that day's cash flows.

### Company NAV

```mermaid
flowchart TD
    A[stg_fund_transactions] --> B[int_fund_transactions_reconciled]
    B --> C[int_fund_transactions_resolved]
    C --> D[int_fund_daily_activity]
    D --> F[int_fund_ownership_history]
    E[int_fund_reference] --> F
    E --> I[fct_company_nav]
    F --> I
    G[stg_company_valuations] --> H[int_company_valuations_reconciled]
    H --> I
```

**Grain:** one reconciled fund-company valuation record, retaining the source transaction index.

Ownership is calculated using cumulative commitment divided by the latest available fund size. An effective-dated join applies the ownership available on or before the company valuation date. Look-through NAV is company valuation multiplied by ownership. Missing historical ownership remains unresolved rather than being replaced with zero.

Company identity is scoped to the fund. Other Assets is a reported aggregate, not necessarily an identified operating company.

## Historical reconciliation and audit

```mermaid
flowchart LR
    F[Fund staging] --> FR[Fund reconciliation]
    C[Company staging] --> CR[Company reconciliation]
    F --> FC[audit_fund_extract_comparison]
    C --> CC[audit_company_extract_comparison]
    FC --> S[audit_extract_summary]
    CC --> S
    FR --> R[Resolved fund transactions]
    R --> M[Fund NAV]
    CR --> N[Company NAV]
    FC -. Historical changes .-> H[audit_fund_transaction_changes]
    R -. Competing valuations .-> V[audit_superseded_fund_valuations]
```

This is a conceptual audit flow, not an exact representation of dbt `ref()` dependencies.

Records are reconciled using their business keys and extract precedence. The latest extract wins when a record is corrected. Records absent from a subsequent extract are retained rather than assumed deleted. Competing fund valuations are resolved using the highest transaction index, an explicit assessment assumption.

The financial marts represent the latest restated history. They do not reconstruct what was known at an earlier publication date.

## Reporting semantics

- Fund snapshots select the latest NAV observation for each fund on or before the reporting cutoff.
- Company snapshots select the latest reported valuation date for each fund on or before the cutoff, retaining holdings reported on that date.
- Company snapshot completeness is not guaranteed by the source data. Individual holdings are not independently carried forward to manufacture a complete portfolio.
- Calculated exposure excludes unresolved ownership calculations. Calculation completeness is distinct from coverage of the underlying portfolio.
- Fund NAV and calculated company exposure are not forced to reconcile.
- Capital activity represents the supplied transaction history, not necessarily lifetime fund activity.
- Currency is not specified in the source extracts; monetary outputs therefore do not assume a currency symbol.

## Data assurance

The original assessment includes automated dbt data tests and synthetic unit tests covering financial calculations, reconciliation and model integrity. Audit outputs make historical changes and unresolved calculations visible to consumers.

GitHub Actions is designed to rebuild the pipeline and validate the reporting components in a clean environment. The workflow configuration and its execution results should be checked before submission.

## Generated dbt documentation

From the repository root, after ingestion and a successful dbt build:

```powershell
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir .
```

Open the local documentation interface at `http://localhost:8080` to inspect model descriptions, columns, tests and actual lineage.

## Production evolution

The proof of concept uses full-history rebuilds and a local analytical database to prioritise reproducibility within the assessment time limit. A production implementation could introduce immutable object storage, extract manifests and checksums, incremental processing with historical correction propagation, orchestration, managed analytical storage, access controls and operational monitoring.

Historical publication reproducibility would require retaining both effective dates and knowledge dates, rather than relying solely on latest-restated financial history. Fund-size history and source completeness would also require explicit upstream data contracts.

Financial calculations should remain centralised in dbt. Shared reporting snapshot queries should be consolidated across consumption channels to avoid semantic drift. Production deployment and these additional controls are outside the original assessment scope.
