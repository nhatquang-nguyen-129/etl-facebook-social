{#
    Pivot long-format (metric, value) rows into wide columns for the given metric list.
    Must be used inside an aggregate query grouped by the grain columns.
#}
{% macro pivot_metrics(metrics, metric_column='metric', value_column='value') %}
    {% for metric in metrics %}
        max(if({{ metric_column }} = '{{ metric }}', {{ value_column }}, null)) as {{ metric }}{% if not loop.last %},{% endif %}
    {% endfor %}
{% endmacro %}
