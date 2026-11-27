select
    fund_name,
    company_name,
    transaction_type,
    transaction_date,
    transaction_index,
    source_extract,
    count(*) as record_count

from {{ ref('stg_company_valuations') }}

group by
    fund_name,
    company_name,
    transaction_type,
    transaction_date,
    transaction_index,
    source_extract

having count(*) > 1