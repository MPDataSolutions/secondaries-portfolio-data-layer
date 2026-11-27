with expected_dates as (

    select distinct
        fund_name,
        transaction_date as nav_date

    from {{ ref('int_fund_transactions_resolved') }}

),

actual_dates as (

    select
        fund_name,
        nav_date

    from {{ ref('fct_fund_nav') }}

)

select
    coalesce(expected.fund_name, actual.fund_name)
        as fund_name,

    coalesce(expected.nav_date, actual.nav_date)
        as nav_date,

    case
        when expected.fund_name is null
            then 'unexpected_nav_date'
        else 'missing_nav_date'
    end as validation_issue

from expected_dates as expected

full outer join actual_dates as actual
    on expected.fund_name = actual.fund_name
    and expected.nav_date = actual.nav_date

where expected.fund_name is null
    or actual.fund_name is null