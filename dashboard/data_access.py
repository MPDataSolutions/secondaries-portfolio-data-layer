
"""Read-only access to validated portfolio reporting models."""

from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "portfolio.duckdb"


def query(sql, parameters=None):
    """Execute a parameterised read-only reporting query."""

    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            "Database not found. Run ingestion and dbt build."
        )

    with duckdb.connect(
        str(DATABASE_PATH),
        read_only=True,
    ) as connection:

        return connection.execute(
            sql,
            parameters or [],
        ).fetchdf()


def get_reporting_dates():
    """Return available financial observation dates."""

    return query("""
        select distinct observation_date
        from (
            select nav_date as observation_date
            from main_marts.fct_fund_nav

            union all

            select valuation_date as observation_date
            from main_marts.fct_company_nav
        ) as observations
        order by observation_date
    """)


def get_fund_history(reporting_date):
    """Return fund NAV history through the reporting cutoff."""

    return query("""
        select
            fund_name,
            nav_date,
            commitment_amount,
            capital_call_amount,
            distribution_amount,
            valuation_amount,
            cumulative_commitment_amount,
            fund_nav,
            nav_calculation_method
        from main_marts.fct_fund_nav
        where nav_date <= ?
        order by fund_name, nav_date
    """, [reporting_date])


def get_fund_snapshot(reporting_date):
    """Return the latest available NAV per fund."""

    return query("""
        select
            fund_name,
            nav_date,
            fund_nav,
            cumulative_commitment_amount,
            latest_valuation_date,
            nav_calculation_method
        from main_marts.fct_fund_nav
        where nav_date <= ?
        qualify row_number() over (
            partition by fund_name
            order by nav_date desc
        ) = 1
        order by fund_nav desc, fund_name
    """, [reporting_date])


def get_company_snapshot(reporting_date):
    """Return each fund's latest reported company snapshot."""

    return query("""
        with latest_snapshots as (
            select
                fund_name,
                max(valuation_date) as snapshot_date
            from main_marts.fct_company_nav
            where valuation_date <= ?
            group by fund_name
        )

        select
            company.fund_name,
            company.company_name,
            company.valuation_date,
            company.company_valuation,
            company.ownership_percentage,
            company.look_through_nav,
            coalesce(
                company.sector, 'Unclassified'
            ) as sector,
            coalesce(
                company.country, 'Unclassified'
            ) as country,
            company.calculation_status
        from main_marts.fct_company_nav as company
        inner join latest_snapshots as snapshot
            on company.fund_name = snapshot.fund_name
            and company.valuation_date =
                snapshot.snapshot_date
        order by
            company.look_through_nav desc nulls last,
            company.fund_name,
            company.company_name
    """, [reporting_date])


def get_company_history(reporting_date):
    """Return historical fund-company valuation observations."""

    return query("""
        select
            fund_name,
            company_name,
            valuation_date,
            company_valuation,
            ownership_percentage,
            look_through_nav,
            calculation_status
        from main_marts.fct_company_nav
        where valuation_date <= ?
        order by
            fund_name,
            company_name,
            valuation_date
    """, [reporting_date])


def get_capital_activity(reporting_date):
    """Return cumulative capital activity by fund."""

    return query("""
        select
            fund_name,
            sum(commitment_amount) as committed_capital,
            sum(capital_call_amount) as called_capital,
            -sum(distribution_amount) as distributions_received
        from main_marts.fct_fund_nav
        where nav_date <= ?
        group by fund_name
        order by fund_name
    """, [reporting_date])


def get_restatements(reporting_date):
    """Return known historical transaction corrections."""

    return query("""
        select
            fund_name,
            transaction_type,
            transaction_date,
            previous_transaction_amount,
            revised_transaction_amount,
            transaction_amount_change,
            previous_source_extract,
            revised_source_extract
        from main_audit.audit_fund_transaction_changes
        where transaction_date <= ?
        order by fund_name, transaction_date
    """, [reporting_date])


def get_quality_exceptions(reporting_date):
    """Return unresolved historical company NAV records."""

    return query("""
        select
            fund_name,
            company_name,
            valuation_date,
            company_valuation,
            ownership_percentage,
            look_through_nav,
            calculation_status
        from main_marts.fct_company_nav
        where calculation_status <> 'calculated'
            and valuation_date <= ?
        order by fund_name, valuation_date, company_name
    """, [reporting_date])
