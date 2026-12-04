# dbt for Facebook Social

## Purpose

- Materialize analytical marts from raw tables in `{COMPANY}_dataset_facebook_social_raw`

- Executed by `dbt/run.py` with `dbt build --select tag:mart` at the end of each DAG run

---

## Layers

| Layer | Materialization | Models |
|---|---|---|
| `stg` | ephemeral | `stg_page_insights`, `stg_page_metadata`, `stg_post_metadata`, `stg_post_insights` – union of all per-page raw tables via macro `union_raw_tables` |
| `int` | ephemeral | `int_page_insights_daily` (pivot), `int_page_latest_metadata`, `int_post_latest_snapshot` (latest snapshot, pivot) |
| `mart` | table | `mart_page_insights`, `mart_post_performance` |

---

## Marts (data contract for downstream SaaS dashboard)

- `{COMPANY}_table_facebook_social_all_all_page_insights` – grain `page_id × date`; one column per metric in `vars.page_metrics` + daily `followers_count` snapshot

- `{COMPANY}_table_facebook_social_all_all_post_performance` – grain `post_id`; post metadata, `content_type`, ICT time dimensions, latest lifetime metrics, `engagements`, `engagement_rate`

- Column names and grain are a contract: do not rename / drop columns without notifying downstream consumers

---

## Adding a metric

1. Add it to the `metrics` list in `etl/extract_page_insights.py` / `etl/extract_post_insights.py`

2. Add it to `vars.page_metrics` / `vars.post_metrics` in `dbt_project.yml`

3. Raw tables need no schema change (long format)
