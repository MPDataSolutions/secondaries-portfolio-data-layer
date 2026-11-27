{{ config(severity='warn') }}

select
    fund_name,
    nav_date,
    fund_nav,
    latest_valuation_amount,
    net_cash_flow_since_valuation

from {{ ref('fct_fund_nav') }}

where fund_nav < 0