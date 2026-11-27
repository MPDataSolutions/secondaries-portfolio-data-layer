select
    fund_name,
    company_name,
    transaction_type,
    transaction_date,
    transaction_index,
    count(*) as record_count

from {{ ref('int_company_valuations_reconciled') }}

group by
    fund_name,
    company_name,
    transaction_type,
    transaction_date,
    transaction_index

having count(*) > 1