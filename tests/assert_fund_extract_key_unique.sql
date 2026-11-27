select
    fund_name,
    transaction_type,
    transaction_date,
    transaction_index,
    source_extract,
    count(*) as record_count

from {{ ref('stg_fund_transactions') }}

group by
    fund_name,
    transaction_type,
    transaction_date,
    transaction_index,
    source_extract

having count(*) > 1