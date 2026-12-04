{{
  config(
    materialized = 'ephemeral',
    tags = ['stg', 'facebook', 'post']
  )
}}

{{ union_raw_tables('post_insights', {
    'department': 'string',
    'account': 'string',
    'page_id': 'string',
    'post_id': 'string',
    'snapshot_date': 'date',
    'metric': 'string',
    'value': 'float64',
    'value_breakdown': 'string'
}) }}
