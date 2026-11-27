select
    fund_name,
    transaction_type,
    transaction_date,
    transaction_index,
    count(*) as record_count

from {{ ref('int_fund_transactions_reconciled') }}

group by
    fund_name,
    transaction_type,
    transaction_date,
    transaction_index

having count(*) > 1