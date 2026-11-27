{{ config(severity='warn') }}

with fund_transactions as (

    select
        'fund_transactions' as dataset,
        fund_name,
        transaction_date,
        source_extract,
        source_extract_date,
        source_file
    from {{ ref('stg_fund_transactions') }}

),

company_valuations as (

    select
        'company_valuations' as dataset,
        fund_name,
        transaction_date,
        source_extract,
        source_extract_date,
        source_file
    from {{ ref('stg_company_valuations') }}

),

combined as (

    select
        dataset,
        fund_name,
        transaction_date,
        source_extract,
        source_extract_date,
        source_file
    from fund_transactions

    union all

    select
        dataset,
        fund_name,
        transaction_date,
        source_extract,
        source_extract_date,
        source_file
    from company_valuations

)

select
    dataset,
    fund_name,
    transaction_date,
    source_extract,
    source_extract_date,
    source_file
from combined
where transaction_date > source_extract_date