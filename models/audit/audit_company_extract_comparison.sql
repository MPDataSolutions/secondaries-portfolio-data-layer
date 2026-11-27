{{ compare_extracts(
    model_name='stg_company_valuations',
    key_columns=[
        'fund_name',
        'company_name',
        'transaction_type',
        'transaction_date',
        'transaction_index'
    ],
    value_columns=[
        'transaction_amount',
        'sector',
        'country',
        'region'
    ]
) }}