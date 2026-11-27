with fund_transactions as (

    select
        fund_name,
        transaction_date,
        transaction_type,
        transaction_amount,
        source_extract_date

    from {{ ref('int_fund_transactions_resolved') }}

)

select
    fund_name,
    transaction_date,

    sum(
        case
            when transaction_type = 'commitment'
                then transaction_amount
            else 0
        end
    ) as commitment_amount,

    sum(
        case
            when transaction_type = 'call'
                then transaction_amount
            else 0
        end
    ) as capital_call_amount,

    sum(
        case
            when transaction_type = 'distribution'
                then transaction_amount
            else 0
        end
    ) as distribution_amount,

    max(
        case
            when transaction_type = 'valuation'
                then transaction_amount
        end
    ) as valuation_amount,

    count(*) as transaction_count,

    max(source_extract_date) as latest_source_extract_date

from fund_transactions

group by
    fund_name,
    transaction_date