select
    fund_name,
    company_name,
    valuation_date,
    count(*) as record_count

from {{ ref('fct_company_nav') }}

group by
    fund_name,
    company_name,
    valuation_date

having count(*) > 1