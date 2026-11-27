with raw_counts as (

    select
        'fund_transactions' as dataset,
        source_extract,
        count(*) as record_count
    from {{ source('portfolio_raw', 'fund_data') }}
    group by source_extract

    union all

    select
        'company_valuations' as dataset,
        source_extract,
        count(*) as record_count
    from {{ source('portfolio_raw', 'company_data') }}
    group by source_extract

),

staging_counts as (

    select
        'fund_transactions' as dataset,
        source_extract,
        count(*) as record_count
    from {{ ref('stg_fund_transactions') }}
    group by source_extract

    union all

    select
        'company_valuations' as dataset,
        source_extract,
        count(*) as record_count
    from {{ ref('stg_company_valuations') }}
    group by source_extract

),

reconciliation as (

    select
        coalesce(
            raw_counts.dataset,
            staging_counts.dataset
        ) as dataset,

        coalesce(
            raw_counts.source_extract,
            staging_counts.source_extract
        ) as source_extract,

        coalesce(
            raw_counts.record_count, 0
        ) as raw_record_count,

        coalesce(
            staging_counts.record_count, 0
        ) as staging_record_count

    from raw_counts

    full outer join staging_counts
        on raw_counts.dataset = staging_counts.dataset
        and raw_counts.source_extract = staging_counts.source_extract

)

select
    dataset,
    source_extract,
    raw_record_count,
    staging_record_count
from reconciliation
where raw_record_count <> staging_record_count