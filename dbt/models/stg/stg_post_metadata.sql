{{
  config(
    materialized = 'ephemeral',
    tags = ['stg', 'facebook', 'post']
  )
}}

{{ union_raw_tables('post_metadata', {
    'department': 'string',
    'account': 'string',
    'page_id': 'string',
    'post_id': 'string',
    'created_time': 'timestamp',
    'updated_time': 'timestamp',
    'message': 'string',
    'hashtags': 'string',
    'permalink_url': 'string',
    'full_picture': 'string',
    'status_type': 'string',
    'is_published': 'bool'
}) }}
