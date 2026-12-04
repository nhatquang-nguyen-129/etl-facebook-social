{{
  config(
    materialized = 'ephemeral',
    tags = ['int', 'facebook', 'page']
  )
}}

-- Pivot long-format Page insights into one row per page_id per date
select
    department,
    account,
    page_id,
    date,
    {{ pivot_metrics(var('page_metrics')) }}
from {{ ref('stg_page_insights') }}
group by
    department,
    account,
    page_id,
    date
