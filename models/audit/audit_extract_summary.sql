with combined_changes as (

    select
        'fund' as dataset,
        change_status

    from {{ ref('audit_fund_extract_comparison') }}

    union all

    select
        'company' as dataset,
        change_status

    from {{ ref('audit_company_extract_comparison') }}

)

select
    dataset,
    change_status,
    count(*) as record_count

from combined_changes

group by
    dataset,
    change_status