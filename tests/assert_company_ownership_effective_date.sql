select
    fund_name,
    company_name,
    valuation_date,
    ownership_effective_date

from {{ ref('fct_company_nav') }}

where ownership_effective_date > valuation_date