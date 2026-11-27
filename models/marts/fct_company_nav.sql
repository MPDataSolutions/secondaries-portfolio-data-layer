with company_valuations as (

    select
        fund_name,
        company_name,
        transaction_date as valuation_date,
        transaction_amount as company_valuation,
        transaction_index,
        sector,
        country,
        region,
        source_extract,
        source_extract_date,
        source_file

    from {{ ref('int_company_valuations_reconciled') }}

),

ownership_history as (

    select
        fund_name,
        effective_date,
        cumulative_commitment_amount,
        ownership_percentage

    from {{ ref('int_fund_ownership_history') }}

),

fund_reference as (

    select
        fund_name,
        fund_size,
        source_extract_date

    from {{ ref('int_fund_reference') }}

),

valuations_with_ownership as (

    select
        valuations.fund_name,
        valuations.company_name,
        valuations.valuation_date,
        valuations.company_valuation,
        valuations.transaction_index,
        valuations.sector,
        valuations.country,
        valuations.region,
        valuations.source_extract,
        valuations.source_extract_date,
        valuations.source_file,

        ownership.effective_date
            as ownership_effective_date,

        ownership.cumulative_commitment_amount,
        ownership.ownership_percentage

    from company_valuations as valuations

    asof left join ownership_history as ownership
        on valuations.fund_name = ownership.fund_name
        and valuations.valuation_date
            >= ownership.effective_date

)

select
    valuations.fund_name,
    valuations.company_name,
    valuations.valuation_date,
    valuations.company_valuation,

    reference.fund_size,

    valuations.ownership_effective_date,
    valuations.cumulative_commitment_amount,
    valuations.ownership_percentage,

    cast(
        valuations.company_valuation
            * valuations.ownership_percentage
        as decimal(20, 2)
    ) as look_through_nav,

    case
        when reference.fund_name is null
            then 'missing_fund_reference'

        when valuations.ownership_effective_date is null
            then 'missing_commitment_history'

        when valuations.ownership_percentage is null
            then 'invalid_ownership'

        when valuations.ownership_percentage < 0
            or valuations.ownership_percentage > 1
            then 'ownership_out_of_range'

        else 'calculated'
    end as calculation_status,

    'commitment_based' as ownership_method,

    valuations.sector,
    valuations.country,
    valuations.region,
    valuations.transaction_index,
    valuations.source_extract,
    valuations.source_extract_date,
    valuations.source_file,

    reference.source_extract_date
        as fund_size_source_extract_date

from valuations_with_ownership as valuations

left join fund_reference as reference
    on valuations.fund_name = reference.fund_name