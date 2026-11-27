with expected_latest_versions as (

    select
        fund_name,
        company_name,
        transaction_type,
        transaction_date,
        transaction_index,
        max(source_extract_date) as latest_extract_date

    from {{ ref('stg_company_valuations') }}

    group by
        fund_name,
        company_name,
        transaction_type,
        transaction_date,
        transaction_index

),

reconciled_valuations as (

    select
        fund_name,
        company_name,
        transaction_type,
        transaction_date,
        transaction_index,
        source_extract_date

    from {{ ref('int_company_valuations_reconciled') }}

)

select
    expected.fund_name,
    expected.company_name,
    expected.transaction_type,
    expected.transaction_date,
    expected.transaction_index,
    expected.latest_extract_date,
    actual.source_extract_date as selected_extract_date

from expected_latest_versions as expected

left join reconciled_valuations as actual
    on expected.fund_name = actual.fund_name
    and expected.company_name = actual.company_name
    and expected.transaction_type = actual.transaction_type
    and expected.transaction_date = actual.transaction_date
    and expected.transaction_index = actual.transaction_index

where actual.source_extract_date
    is distinct from expected.latest_extract_date