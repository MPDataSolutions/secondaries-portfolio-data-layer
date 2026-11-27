select
    fund_name,
    company_name,
    transaction_date,
    count(*) as valuation_count

from {{ ref('int_company_valuations_reconciled') }}

group by
    fund_name,
    company_name,
    transaction_date

having count(*) > 1