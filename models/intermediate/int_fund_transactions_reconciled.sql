with fund_transactions as (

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

ranked_versions as (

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
        source_file,

        row_number() over (
            partition by
                fund_name,
                transaction_type,
                transaction_date,
                transaction_index
            order by source_extract_date desc
        ) as version_rank,

        count(*) over (
            partition by
                fund_name,
                transaction_type,
                transaction_date,
                transaction_index
        ) as version_count

    from fund_transactions

)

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
    source_file,
    version_count

from ranked_versions

where version_rank = 1