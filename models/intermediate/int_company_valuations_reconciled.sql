with company_valuations as (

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

    from {{ ref('stg_company_valuations') }}

),

ranked_versions as (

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
        source_file,

        row_number() over (
            partition by
                fund_name,
                company_name,
                transaction_type,
                transaction_date,
                transaction_index
            order by source_extract_date desc
        ) as version_rank,

        count(*) over (
            partition by
                fund_name,
                company_name,
                transaction_type,
                transaction_date,
                transaction_index
        ) as version_count

    from company_valuations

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
    source_file,
    version_count

from ranked_versions

where version_rank = 1