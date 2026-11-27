select
    fund_name,
    company_name,
    valuation_date,
    company_valuation,
    ownership_percentage,
    look_through_nav

from {{ ref('fct_company_nav') }}

where look_through_nav is distinct from cast(
    company_valuation * ownership_percentage
    as decimal(20, 2)
)