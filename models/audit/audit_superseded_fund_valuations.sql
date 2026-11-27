with reconciled_valuations as (

    select
        fund_name,
        transaction_date,
        transaction_index,
        transaction_amount,
        source_extract,
        source_file

    from {{ ref('int_fund_transactions_reconciled') }}

    where transaction_type = 'valuation'

),

resolved_valuations as (

    select
        fund_name,
        transaction_date,
        transaction_index,
        transaction_amount,
        source_extract

    from {{ ref('int_fund_transactions_resolved') }}

    where transaction_type = 'valuation'

)

select
    original.fund_name,
    original.transaction_date,

    original.transaction_index
        as superseded_transaction_index,

    resolved.transaction_index
        as selected_transaction_index,

    original.transaction_amount
        as superseded_valuation,

    resolved.transaction_amount
        as selected_valuation,

    resolved.transaction_amount
        - original.transaction_amount
        as valuation_difference,

    original.source_extract
        as superseded_source_extract,

    resolved.source_extract
        as selected_source_extract,

    original.source_file,

    'higher_transaction_index_selected'
        as resolution_reason

from reconciled_valuations as original

inner join resolved_valuations as resolved
    on original.fund_name = resolved.fund_name
    and original.transaction_date
        = resolved.transaction_date

where original.transaction_index
    <> resolved.transaction_index