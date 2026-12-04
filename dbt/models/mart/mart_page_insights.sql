{{
  config(
    alias = var('company') ~ '_table_facebook_social_all_all_page_insights',
    partition_by = {
      "field": "date",
      "data_type": "date"
    },
    cluster_by = ["page_id"],
    tags = ['mart', 'facebook', 'page']
  )
}}

select
    insights.date,
    format_date('%Y-%m', insights.date) as month,
    extract(year from insights.date)    as year,

    insights.department,
    insights.account,
    insights.page_id,
    page.page_name,

    -- Follower snapshot captured by the ETL on that date (NULL before ETL started)
    snapshot.followers_count,
    snapshot.fan_count,

    {% for metric in var('page_metrics') %}
    insights.{{ metric }},
    {% endfor %}

    current_timestamp() as _materialized_at

from {{ ref('int_page_insights_daily') }} insights

left join {{ ref('int_page_latest_metadata') }} page
    on insights.page_id = page.page_id

left join {{ ref('stg_page_metadata') }} snapshot
    on insights.page_id = snapshot.page_id
   and insights.date    = snapshot.snapshot_date
