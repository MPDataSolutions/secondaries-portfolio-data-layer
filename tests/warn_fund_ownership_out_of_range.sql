{{ config(severity='warn') }}

select
    fund_name,
    effective_date,
    cumulative_commitment_amount,
    fund_size,
    ownership_percentage

from {{ ref('int_fund_ownership_history') }}

where ownership_percentage < 0
    or ownership_percentage > 1