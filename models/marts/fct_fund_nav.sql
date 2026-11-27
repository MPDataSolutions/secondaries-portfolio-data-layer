with daily_activity as (

    select
        fund_name,
        transaction_date,
        commitment_amount,
        capital_call_amount,
        distribution_amount,
        valuation_amount,
        transaction_count,
        latest_source_extract_date

    from {{ ref('int_fund_daily_activity') }}

),

valuation_periods as (

    select
        fund_name,
        transaction_date,
        commitment_amount,
        capital_call_amount,
        distribution_amount,
        valuation_amount,
        transaction_count,
        latest_source_extract_date,

        sum(
            case
                when valuation_amount is not null then 1
                else 0
            end
        ) over fund_history as valuation_period,

        max(
            case
                when valuation_amount is not null
                    then transaction_date
            end
        ) over fund_history as latest_valuation_date,

        sum(commitment_amount)
            over fund_history as cumulative_commitment_amount

    from daily_activity

    window fund_history as (
        partition by fund_name
        order by transaction_date
        rows between unbounded preceding and current row
    )

),

nav_components as (

    select
        fund_name,
        transaction_date,
        commitment_amount,
        capital_call_amount,
        distribution_amount,
        valuation_amount,
        transaction_count,
        latest_source_extract_date,
        valuation_period,
        latest_valuation_date,
        cumulative_commitment_amount,

        max(valuation_amount)
            over valuation_history as latest_valuation_amount,

        sum(
            case
                when valuation_amount is not null then 0
                else capital_call_amount + distribution_amount
            end
        ) over valuation_history as net_cash_flow_since_valuation

    from valuation_periods

    window valuation_history as (
        partition by fund_name, valuation_period
        order by transaction_date
        rows between unbounded preceding and current row
    )

)

select
    fund_name,
    transaction_date as nav_date,

    commitment_amount,
    capital_call_amount,
    distribution_amount,
    valuation_amount,

    cumulative_commitment_amount,

    latest_valuation_date,
    latest_valuation_amount,
    net_cash_flow_since_valuation,

    cast(
        coalesce(latest_valuation_amount, 0)
            + net_cash_flow_since_valuation
        as decimal(20, 2)
    ) as fund_nav,

    case
        when valuation_amount is not null
            then 'reported_valuation'

        when latest_valuation_date is null
            then 'cash_flow_only'

        else 'valuation_roll_forward'
    end as nav_calculation_method,

    transaction_count,
    latest_source_extract_date

from nav_components