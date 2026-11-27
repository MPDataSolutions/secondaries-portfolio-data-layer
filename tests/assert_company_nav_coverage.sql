with expected_valuations as (

    select
        fund_name,
        company_name,
        transaction_date as valuation_date

    from {{ ref('int_company_valuations_reconciled') }}

),

actual_valuations as (

    select
        fund_name,
        company_name,
        valuation_date

    from {{ ref('fct_company_nav') }}

)

select
    coalesce(expected.fund_name, actual.fund_name)
        as fund_name,

    coalesce(expected.company_name, actual.company_name)
        as company_name,

    coalesce(expected.valuation_date, actual.valuation_date)
        as valuation_date,

    case
        when expected.fund_name is null
            then 'unexpected_valuation'
        else 'missing_valuation'
    end as validation_issue

from expected_valuations as expected

full outer join actual_valuations as actual
    on expected.fund_name = actual.fund_name
    and expected.company_name = actual.company_name
    and expected.valuation_date = actual.valuation_date

where expected.fund_name is null
    or actual.fund_name is null