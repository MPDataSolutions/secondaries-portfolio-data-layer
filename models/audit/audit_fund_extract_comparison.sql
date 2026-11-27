{{ compare_extracts(
    model_name='stg_fund_transactions',
    key_columns=[
        'fund_name',
        'transaction_type',
        'transaction_date',
        'transaction_index'
    ],
    value_columns=[
        'transaction_amount',
        'fund_size',
        'sector',
        'country',
        'region'
    ]
) }}