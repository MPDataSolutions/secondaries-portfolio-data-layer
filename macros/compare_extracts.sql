{% macro compare_extracts(model_name, key_columns, value_columns) %}

with source_records as (

    select
        {% for column in key_columns + value_columns %}
        {{ column }},
        {% endfor %}
        source_extract,
        source_extract_date

    from {{ ref(model_name) }}

),

extract_dates as (

    select distinct
        source_extract_date

    from source_records

),

ranked_extracts as (

    select
        source_extract_date,
        dense_rank() over (
            order by source_extract_date desc
        ) as extract_rank

    from extract_dates

),

previous_extract as (

    select
        {% for column in key_columns + value_columns %}
        records.{{ column }},
        {% endfor %}
        records.source_extract,
        records.source_extract_date

    from source_records as records

    inner join ranked_extracts as extracts
        on records.source_extract_date
            = extracts.source_extract_date

    where extracts.extract_rank = 2

),

latest_extract as (

    select
        {% for column in key_columns + value_columns %}
        records.{{ column }},
        {% endfor %}
        records.source_extract,
        records.source_extract_date

    from source_records as records

    inner join ranked_extracts as extracts
        on records.source_extract_date
            = extracts.source_extract_date

    where extracts.extract_rank = 1

)

select
    {% for column in key_columns %}
    coalesce(
        latest.{{ column }},
        previous.{{ column }}
    ) as {{ column }},
    {% endfor %}

    previous.source_extract as previous_source_extract,
    latest.source_extract as latest_source_extract,

    {% for column in value_columns %}
    previous.{{ column }} as previous_{{ column }},
    latest.{{ column }} as latest_{{ column }},
    {% endfor %}

    case
        when previous.source_extract is null
            then 'new'

        when latest.source_extract is null
            then 'missing'

        when (
            {% for column in value_columns %}
            latest.{{ column }}
                is distinct from previous.{{ column }}
            {% if not loop.last %} or {% endif %}
            {% endfor %}
        )
            then 'corrected'

        else 'unchanged'

    end as change_status

from previous_extract as previous

full outer join latest_extract as latest
    on
    {% for column in key_columns %}
        previous.{{ column }} = latest.{{ column }}
        {% if not loop.last %} and {% endif %}
    {% endfor %}

{% endmacro %}