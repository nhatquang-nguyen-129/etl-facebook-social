# DAGs for Facebook Social

## Purpose

- Execute Facebook Social DAGs using **predefined runtime configurations** on Cloud Run Jobs triggered by Cloud Scheduler

- Resolve **execution time window** via `MODE` in `main.py`

- Dispatch execution to the **DAG orchestrator** `dags/dags_facebook_social.py`

---

## Runtime contract

| Env | Required | Description |
|---|---|---|
| `COMPANY` | ✅ | Company prefix used in secret, dataset and table names |
| `PROJECT` | ✅ | Google Cloud project |
| `DEPARTMENT` | ✅ | Department / brand owning the page |
| `ACCOUNT` | ✅ | Page alias (one Cloud Run Job per page) |
| `MODE` | ✅ | `today`, `last3days`, `last7days`, `last28days`, `thismonth`, `lastmonth` |
| `POST_LOOKBACK_DAYS` | – | Refresh posts created up to N days before `start_date` (default `28`) |
| `API_VERSION` | – | Pin Graph API version |

---

## Flow

```
main.py ── resolve MODE ── Secret Manager (page_id, system token)
   └─ dags_facebook_social
        ├─ extract_page_token (retry)
        ├─ ThreadPoolExecutor
        │    ├─ _dags_page_insights : page metadata snapshot → page insights (30-day windows)
        │    └─ _dags_post_insights : post metadata (start_date - POST_LOOKBACK_DAYS) → post insights snapshot
        └─ dbt build --select tag:mart   (once, after both DAGs succeed)
```

- Retry loops are written inline in each DAG (same as the Facebook Ads repository): only errors flagged `retryable = True` are retried, waiting `60 + (attempt - 1) * 30` seconds

- Post insights retry only the failed `post_id`(s); posts still failing keep their engagement counts

---

## Suggested schedules

| Scheduler | MODE | Purpose |
|---|---|---|
| Daily 07:00 ICT | `last3days` | Daily refresh; posts of the last 28 days are re-snapshotted |
| Monday 08:00 ICT | `last28days` | Catch late Page Insights restatements |
