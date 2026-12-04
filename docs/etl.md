# ETL for Facebook Social

## Purpose

- **Extract** Facebook Page organic data from `Facebook Graph API` via `facebook-business` SDK (`Page`, `PagePost`)

- **Transform** raw records into `normalized long-format schema`

- **Load** transformed data into `Google BigQuery` raw tables using idempotent `UPSERT` strategy

---

## Extract

- `extract_page_token` exchanges the System User token for a Page access token

- `extract_page_metadata` reads `id, name, username, category, link, fan_count, followers_count`

- `extract_page_insights` calls `Page.get_insights(period=day, since, until)`; Graph API `until` is exclusive so `end_date + 1 day` is sent

- `extract_post_metadata` calls `Page.get_posts(since, until)` and flattens `reactions` / `comments` / `shares` total counts

- `extract_post_insights` calls `PagePost.get_insights(period=lifetime)` for each post and returns `failed_post_ids` / `retryable` in `DataFrame.attrs`

- Metrics are declared in the `metrics` list inside `extract_page_insights` and `extract_post_insights`. Meta deprecates metrics regularly: when a batch request fails with error `100`, the extractor falls back to metric-by-metric requests and **skips invalid metrics with a warning** instead of failing the job

- Each extract function initializes its own `FacebookSession` / `FacebookAdsApi` and classifies errors inline: `190` is non-retryable (re-authentication required), HTTP 5xx and throttling codes `1, 2, 4, 17, 32, 613, 80001` are retryable

- Graph API version can be pinned with env `API_VERSION` (e.g. `v24.0`); otherwise the SDK default is used

---

## Transform

- Insights values are normalized inline in the transform: numbers → `value`; dicts (e.g. reactions by type) → summed `value` + JSON `value_breakdown`

- Page insights `date` = `end_time - 1 day` (Graph API daily values end at the next day boundary, Pacific time)

- Post `created_time` / `updated_time` are stored as UTC timestamps; conversion to `Asia/Ho_Chi_Minh` happens in dbt marts

- Post `hashtags` are extracted from `message` (lowercase, comma-separated) to support campaign tagging downstream

- Post engagement counts are unpivoted into metrics `reactions_total`, `comments_total`, `shares_total` of the post insights snapshot

---

## Load

| Entity | Raw table suffix | Upsert keys | Partition | Cluster |
|---|---|---|---|---|
| Page metadata | `page_metadata` | `page_id, snapshot_date` | `snapshot_date` | `page_id` |
| Page insights | `page_insights` | `page_id, date, metric` | `date` | `page_id, metric` |
| Post metadata | `post_metadata` | `post_id` | – | `page_id, post_id` |
| Post insights | `post_insights` | `post_id, snapshot_date, metric` | `snapshot_date` | `page_id, post_id` |

- Raw table direction: `{PROJECT}.{COMPANY}_dataset_facebook_social_raw.{COMPANY}_table_facebook_social_{DEPARTMENT}_{ACCOUNT}_{suffix}`

- Every raw row carries explicit `department` and `account` columns: dbt never parses them from table names

- Long format `(metric, value)` means adding or removing a metric never changes the table schema
