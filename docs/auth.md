# Authentication for Facebook Social

## Purpose

- Authenticate **Google Cloud Platform** services (Secret Manager, BigQuery) via Application Default Credentials locally and the Cloud Run service account in production

- Authenticate **Facebook Graph API** with a **System User access token** owned by the parent company Business Portfolio

- Exchange the System User token for a **Page access token** at runtime (required by Page Insights / Post Insights endpoints)

---

## Meta setup (one-off)

- The parent company Business Portfolio owns the Meta App (type *Business*) and one **System User**

- Each subsidiary shares its Page with the parent Portfolio via **partner access** (read-only tasks: view content & insights)

- The parent Portfolio admin assigns the shared Page to the System User

- Generate a System User token with permissions `pages_show_list`, `pages_read_engagement`, `read_insights` (no write permission)

---

## Secret Manager contract

| Secret ID | Value |
|---|---|
| `{COMPANY}_secret_all_facebook_token_access_system` | System User access token (shared by all pages) |
| `{COMPANY}_secret_{DEPARTMENT}_facebook_page_id_{ACCOUNT}` | Page ID of the page handled by this job |

- `main.py` and `backfill/backfill_facebook_social.py` initialize the Secret Manager client and resolve both secrets inline (same as the Facebook Ads repository)

- The access token is never printed; the page_id is printed for traceability

- `etl/extract_page_token.extract_page_token` calls `GET /{page_id}?fields=access_token` to obtain the Page access token

---

## Local setup

- Install Google Cloud SDK then login with Application Default Credentials
```bash
gcloud auth application-default login
```

- Grant your account `Secret Manager Secret Accessor` and `BigQuery Data Editor` + `BigQuery Job User` on the target project

---

## Cloud Run service account

- `roles/secretmanager.secretAccessor` on the two secrets above

- `roles/bigquery.dataEditor` on `{COMPANY}_dataset_facebook_social_raw` and `{COMPANY}_dataset_facebook_social_mart`

- `roles/bigquery.jobUser` on the project
