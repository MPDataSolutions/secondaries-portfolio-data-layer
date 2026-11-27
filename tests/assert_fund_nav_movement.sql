with nav_history as (

    select
        fund_name,
        nav_date,
        capital_call_amount,
        distribution_amount,
        valuation_amount,
        fund_nav,

        lag(fund_nav) over (
            partition by fund_name
            order by nav_date
        ) as previous_nav

    from {{ ref('fct_fund_nav') }}

),

expected_movements as (

    select
        fund_name,
        nav_date,
        fund_nav,
        previous_nav,
        capital_call_amount,
        distribution_amount,

        coalesce(previous_nav, 0)
            + capital_call_amount
            + distribution_amount as expected_nav

    from nav_history

    where valuation_amount is null

)

select
    fund_name,
    nav_date,
    previous_nav,
    capital_call_amount,
    distribution_amount,
    expected_nav,
    fund_nav

from expected_movements

where fund_nav is distinct from expected_nav