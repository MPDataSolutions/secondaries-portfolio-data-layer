{% macro clean_text(column_name) %}
    nullif(trim({{ column_name }}), '')
{% endmacro %}


{% macro parse_transaction_date(column_name) %}
    cast(
        try_strptime(trim({{ column_name }}), '%d/%m/%Y')
        as date
    )
{% endmacro %}


{% macro standardise_country(column_name) %}
    case
        when upper(trim({{ column_name }})) in ('USA', 'UNITED STATES')
            then 'United States'
        else {{ clean_text(column_name) }}
    end
{% endmacro %}