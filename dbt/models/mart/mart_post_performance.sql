{{
  config(
    alias = var('company') ~ '_table_facebook_social_all_all_post_performance',
    partition_by = {
      "field": "created_date",
      "data_type": "date"
    },
    cluster_by = ["page_id", "post_id"],
    tags = ['mart', 'facebook', 'post']
  )
}}

select
    date(post.created_time, 'Asia/Ho_Chi_Minh')                         as created_date,
    datetime(post.created_time, 'Asia/Ho_Chi_Minh')                     as created_datetime_ict,
    extract(hour from datetime(post.created_time, 'Asia/Ho_Chi_Minh'))  as created_hour_ict,
    format_date('%A', date(post.created_time, 'Asia/Ho_Chi_Minh'))      as created_weekday,

    post.department,
    post.account,
    post.page_id,
    page.page_name,
    post.post_id,

    post.message,
    post.hashtags,
    post.permalink_url,
    post.full_picture,
    post.status_type,

    case
        when post.status_type = 'added_video'                    then 'video'
        when post.status_type = 'added_photos'                   then 'photo'
        when post.status_type = 'shared_story'                   then 'link_or_share'
        when post.status_type = 'mobile_status_update'           then 'status'
        when post.status_type is null                            then 'unknown'
        else post.status_type
    end as content_type,

    snapshot.snapshot_date,

    {% for metric in var('post_metrics') %}
    snapshot.{{ metric }},
    {% endfor %}
    snapshot.reactions_by_type,

    coalesce(snapshot.reactions_total, 0)
      + coalesce(snapshot.comments_total, 0)
      + coalesce(snapshot.shares_total, 0)                              as engagements,

    safe_divide(
        coalesce(snapshot.reactions_total, 0)
          + coalesce(snapshot.comments_total, 0)
          + coalesce(snapshot.shares_total, 0),
        snapshot.post_impressions_unique
    )                                                                   as engagement_rate,

    current_timestamp() as _materialized_at

from {{ ref('stg_post_metadata') }} post

left join {{ ref('int_post_latest_snapshot') }} snapshot
    on post.post_id = snapshot.post_id

left join {{ ref('int_page_latest_metadata') }} page
    on post.page_id = page.page_id
