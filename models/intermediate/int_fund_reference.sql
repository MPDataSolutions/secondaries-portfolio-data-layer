with fund_records as (

    select
        fund_name,
        fund_size,
        source_extract_date

    from {{ ref('stg_fund_transactions') }}

),

latest_fund_extract as (

    select
        fund_name,
        max(source_extract_date) as source_extract_date

    from fund_records

    group by fund_name

),

latest_fund_records as (

    select
        records.fund_name,
        records.fund_size,
        records.source_extract_date

    from fund_records as records

    inner join latest_fund_extract as latest
        on records.fund_name = latest.fund_name
        and records.source_extract_date
            = latest.source_extract_date

)

select
    fund_name,
    fund_size,
    source_extract_date

from latest_fund_records

group by
    fund_name,
    fund_size,
    source_extract_date