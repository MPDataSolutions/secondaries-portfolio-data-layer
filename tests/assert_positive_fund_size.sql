select
    fund_name,
    fund_size,
    transaction_date,
    source_extract,
    source_file

from {{ ref('stg_fund_transactions') }}

where fund_size <= 0