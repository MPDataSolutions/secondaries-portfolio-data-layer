with commitment_activity as (

    select
        fund_name,
        transaction_date,
        commitment_amount

    from {{ ref('int_fund_daily_activity') }}

    where commitment_amount <> 0

),

commitment_history as (

    select
        fund_name,
        transaction_date as effective_date,

        sum(commitment_amount) over (
            partition by fund_name
            order by transaction_date
            rows between unbounded preceding and current row
        ) as cumulative_commitment_amount

    from commitment_activity

),

fund_reference as (

    select
        fund_name,
        fund_size,
        source_extract_date

    from {{ ref('int_fund_reference') }}

)

select
    history.fund_name,
    history.effective_date,
    history.cumulative_commitment_amount,
    reference.fund_size,

    cast(
        history.cumulative_commitment_amount
            / nullif(reference.fund_size, 0)
        as decimal(20, 12)
    ) as ownership_percentage,

    reference.source_extract_date
        as fund_size_source_extract_date

from commitment_history as history

inner join fund_reference as reference
    on history.fund_name = reference.fund_name