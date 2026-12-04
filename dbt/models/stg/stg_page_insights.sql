{{
  config(
    materialized = 'ephemeral',
    tags = ['stg', 'facebook', 'page']
  )
}}

{{ union_raw_tables('page_insights', {
    'department': 'string',
    'account': 'string',
    'page_id': 'string',
    'date': 'date',
    'metric': 'string',
    'value': 'float64',
    'value_breakdown': 'string'
}) }}
