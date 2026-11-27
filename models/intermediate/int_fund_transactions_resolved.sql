with reconciled_transactions as (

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

    from {{ ref('int_fund_transactions_reconciled') }}

),

ranked_transactions as (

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
        version_count,

        row_number() over (
            partition by
                fund_name,
                transaction_type,
                transaction_date
            order by transaction_index desc
        ) as transaction_rank

    from reconciled_transactions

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

from ranked_transactions

where
    transaction_type <> 'valuation'
    or transaction_rank = 1