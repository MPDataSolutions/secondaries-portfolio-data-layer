select
    fund_name,
    transaction_date,
    count(*) as valuation_count

from {{ ref('int_fund_transactions_resolved') }}

where transaction_type = 'valuation'

group by
    fund_name,
    transaction_date

having count(*) > 1