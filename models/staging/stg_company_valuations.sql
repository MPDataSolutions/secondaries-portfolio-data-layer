with source_data as (

    select
        fund_name,
        company_name,
        transaction_type,
        transaction_index,
        transaction_date,
        transaction_amount,
        sector,
        country,
        region,
        source_extract,
        source_extract_date,
        source_file
    from {{ source('portfolio_raw', 'company_data') }}

),

standardised as (

    select
        {{ clean_text('fund_name') }} as fund_name,
        {{ clean_text('company_name') }} as company_name,

        lower(
            {{ clean_text('transaction_type') }}
        ) as transaction_type,

        try_cast(
            transaction_index as decimal(20, 10)
        ) as transaction_index,

        {{ parse_transaction_date('transaction_date') }}
            as transaction_date,

        try_cast(
            transaction_amount as decimal(20, 2)
        ) as transaction_amount,

        {{ clean_text('sector') }} as sector,
        {{ standardise_country('country') }} as country,
        {{ clean_text('region') }} as region,

        source_extract,
        source_extract_date,
        source_file

    from source_data

)

select
    fund_name,
    company_name,
    transaction_type,
    transaction_index,
    transaction_date,
    transaction_amount,
    sector,
    country,
    region,
    source_extract,
    source_extract_date,
    source_file
from standardised