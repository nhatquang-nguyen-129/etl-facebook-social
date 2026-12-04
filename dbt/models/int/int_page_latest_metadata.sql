{{
  config(
    materialized = 'ephemeral',
    tags = ['int', 'facebook', 'page']
  )
}}

-- Latest known Page metadata per page_id
select *
from {{ ref('stg_page_metadata') }}
where true
qualify row_number() over (
    partition by page_id
    order by snapshot_date desc
) = 1
