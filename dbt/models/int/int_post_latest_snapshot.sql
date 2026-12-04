{{
  config(
    materialized = 'ephemeral',
    tags = ['int', 'facebook', 'post']
  )
}}

-- Latest lifetime snapshot per post_id, pivoted into wide metrics
with latest as (

    select *
    from {{ ref('stg_post_insights') }}
    where true
    qualify snapshot_date = max(snapshot_date) over (partition by post_id)

)

select
    post_id,
    max(snapshot_date) as snapshot_date,
    {{ pivot_metrics(var('post_metrics')) }},
    max(if(metric = 'post_reactions_by_type_total', value_breakdown, null)) as reactions_by_type
from latest
group by post_id
