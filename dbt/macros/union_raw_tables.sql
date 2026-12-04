{#
    Union all per-page raw tables matching
    {company}_dataset_facebook_social_raw.{company}_table_facebook_social_%_{table_suffix}

    `columns` is an ordered mapping {column_name: bigquery_type}.
    department / account are read from explicit columns, never parsed from table names.
#}
{% macro union_raw_tables(table_suffix, columns) %}

    {% set raw_schema = var('company') ~ '_dataset_facebook_social_raw' %}
    {% set table_prefix = var('company') ~ '_table_facebook_social_' %}
    {% set table_names = [] %}

    {% if execute %}

        {% set tables_query %}
            select table_name
            from `{{ target.project }}.{{ raw_schema }}.INFORMATION_SCHEMA.TABLES`
            where table_name like '{{ table_prefix }}%_{{ table_suffix }}'
        {% endset %}

        {% set results = run_query(tables_query) %}

        {% if results is not none %}
            {% set table_names = results.columns[0].values() %}
        {% endif %}

    {% endif %}

    {% if table_names | length == 0 %}

        select
        {% for column, data_type in columns.items() %}
            cast(null as {{ data_type }}) as {{ column }}{% if not loop.last %},{% endif %}
        {% endfor %}
        where false

    {% else %}

        {% for table_name in table_names %}

            select
            {% for column, data_type in columns.items() %}
                cast({{ column }} as {{ data_type }}) as {{ column }}{% if not loop.last %},{% endif %}
            {% endfor %}
            from `{{ target.project }}.{{ raw_schema }}.{{ table_name }}`

            {% if not loop.last %} union all {% endif %}

        {% endfor %}

    {% endif %}

{% endmacro %}
