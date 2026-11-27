select
    fund_name,
    effective_date,
    count(*) as record_count

from {{ ref('int_fund_ownership_history') }}

group by
    fund_name,
    effective_date

having count(*) > 1