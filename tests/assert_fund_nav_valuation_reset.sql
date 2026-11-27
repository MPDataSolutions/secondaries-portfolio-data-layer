select
    fund_name,
    nav_date,
    valuation_amount,
    fund_nav

from {{ ref('fct_fund_nav') }}

where valuation_amount is not null
    and fund_nav is distinct from valuation_amount