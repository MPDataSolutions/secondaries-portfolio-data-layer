with historical_versions as (

    select
        fund_name,
        fund_size,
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

    from {{ ref('stg_fund_transactions') }}

),

version_comparison as (

    select
        fund_name,
        transaction_type,
        transaction_index,
        transaction_date,
        transaction_amount,
        fund_size,
        sector,
        country,
        region,
        source_extract,
        source_extract_date,
        source_file,

        lag(source_extract) over transaction_versions
            as previous_source_extract,

        lag(transaction_amount) over transaction_versions
            as previous_transaction_amount,

        lag(fund_size) over transaction_versions
            as previous_fund_size,

        lag(sector) over transaction_versions
            as previous_sector,

        lag(country) over transaction_versions
            as previous_country,

        lag(region) over transaction_versions
            as previous_region

    from historical_versions

    window transaction_versions as (
        partition by
            fund_name,
            transaction_type,
            transaction_date,
            transaction_index
        order by source_extract_date
    )

)

select
    fund_name,
    transaction_type,
    transaction_index,
    transaction_date,

    previous_transaction_amount,
    transaction_amount as revised_transaction_amount,

    transaction_amount - previous_transaction_amount
        as transaction_amount_change,

    previous_fund_size,
    fund_size as revised_fund_size,

    previous_sector,
    sector as revised_sector,

    previous_country,
    country as revised_country,

    previous_region,
    region as revised_region,

    previous_source_extract,
    source_extract as revised_source_extract,
    source_extract_date,
    source_file

from version_comparison

where previous_source_extract is not null
    and (
        transaction_amount is distinct from previous_transaction_amount
        or fund_size is distinct from previous_fund_size
        or sector is distinct from previous_sector
        or country is distinct from previous_country
        or region is distinct from previous_region
    )