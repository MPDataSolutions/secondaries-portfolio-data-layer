select
    fund_name,
    transaction_type,
    transaction_index,
    transaction_date,
    transaction_amount,
    source_extract,
    source_file

from {{ ref('stg_fund_transactions') }}

where
    (
        transaction_type = 'call'
        and transaction_amount < 0
    )
    or
    (
        transaction_type = 'distribution'
        and transaction_amount > 0
    )