"""Canonical reporting SQL; parameterised cutoffs use financial observation dates."""

REPORTING_DATES_SQL = """
        select distinct observation_date
        from (
            select nav_date as observation_date
            from main_marts.fct_fund_nav

            union all

            select valuation_date as observation_date
            from main_marts.fct_company_nav
        ) as observations
        order by observation_date
    """

FUND_HISTORY_SQL = """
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
    """

FUND_SNAPSHOT_SQL = """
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
    """

COMPANY_SNAPSHOT_SQL = """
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
    """

COMPANY_HISTORY_SQL = """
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
    """

CAPITAL_ACTIVITY_SQL = """
        select
            fund_name,
            sum(commitment_amount) as committed_capital,
            sum(capital_call_amount) as called_capital,
            -sum(distribution_amount) as distributions_received
        from main_marts.fct_fund_nav
        where nav_date <= ?
        group by fund_name
        order by fund_name
    """

RESTATEMENTS_SQL = """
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
    """

QUALITY_EXCEPTIONS_SQL = """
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
    """

def project(sql, columns, order_by):
    """Project a canonical query using internal, static column names."""
    return f"select {columns} from ({sql}) as reporting_rows order by {order_by}"

CHART_FUND_HISTORY_SQL = project(FUND_HISTORY_SQL, "fund_name, nav_date, fund_nav", "fund_name, nav_date")
CHART_FUND_SNAPSHOT_SQL = project(FUND_SNAPSHOT_SQL, "fund_name, nav_date, fund_nav", "fund_nav desc, fund_name")
CHART_COMPANY_SNAPSHOT_SQL = project(COMPANY_SNAPSHOT_SQL, "fund_name, company_name, valuation_date, look_through_nav, sector, country, calculation_status", "fund_name, company_name")
CHART_COMPANY_HISTORY_SQL = f"""
    select valuation_date, look_through_nav, calculation_status
    from ({COMPANY_HISTORY_SQL}) as history
    where fund_name = ? and company_name = ?
    order by valuation_date
"""
LATEST_REPORTING_DATE_SQL = f"select max(observation_date) from ({REPORTING_DATES_SQL}) as dates"

CHART_RESTATEMENTS_SQL = """
        select
            fund_name,
            transaction_date,
            previous_transaction_amount,
            revised_transaction_amount,
            transaction_amount_change
        from main_audit.audit_fund_transaction_changes
        where transaction_type = 'valuation'
            and transaction_amount_change <> 0
            and transaction_date <= ?
        order by
            abs(transaction_amount_change) desc,
            fund_name,
            transaction_date,
            transaction_index,
            source_extract_date
        limit 10
    """
