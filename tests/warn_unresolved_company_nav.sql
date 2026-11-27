{{ config(severity='warn') }}

select
    fund_name,
    company_name,
    valuation_date,
    company_valuation,
    calculation_status

from {{ ref('fct_company_nav') }}

where calculation_status <> 'calculated'