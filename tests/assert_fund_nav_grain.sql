select
    fund_name,
    nav_date,
    count(*) as record_count

from {{ ref('fct_fund_nav') }}

group by
    fund_name,
    nav_date

having count(*) > 1