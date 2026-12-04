{{
  config(
    materialized = 'ephemeral',
    tags = ['stg', 'facebook', 'page']
  )
}}

{{ union_raw_tables('page_metadata', {
    'department': 'string',
    'account': 'string',
    'page_id': 'string',
    'snapshot_date': 'date',
    'page_name': 'string',
    'page_username': 'string',
    'page_category': 'string',
    'page_link': 'string',
    'fan_count': 'int64',
    'followers_count': 'int64'
}) }}
