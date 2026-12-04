This repository integrates **Facebook Page organic data** (Page insights, posts and post insights), supporting both **daily synchronization** and **historical backfills**.

---

## Overview

> **This README documents the behavior and scope of the current development branch:**
> **`branch_1x`**

`branch_1x` represents the active **1.x development line**.

```
Cloud Scheduler → Cloud Run Job (main.py) → Graph API → BigQuery raw → dbt → BigQuery mart
```

| Folder | Purpose |
|---|---|
| `main.py` | Production entrypoint (env `COMPANY`, `PROJECT`, `DEPARTMENT`, `ACCOUNT`, `MODE`) |
| `auth/` | Google Secret Manager helper |
| `dags/` | Orchestration: page DAG, post DAG, retry utilities |
| `etl/` | Extract / transform / load per entity |
| `plugins/` | Internal Google BigQuery loader (INSERT / UPSERT) |
| `backfill/` | Manual historical backfill entrypoint |
| `dbt/` | stg → int → mart models |
| `tests/` | Unit tests for transforms with JSON fixtures |
| `docs/` | Detailed documentation |

## Documentation

- [Authentication](docs/auth.md)
- [ETL](docs/etl.md)
- [DAGs](docs/dags.md)
- [Backfill](docs/backfill.md)
- [dbt](docs/dbt.md)
- [Plugins](docs/plugins.md)
- [Requirements](docs/requirements.md)

## Tests

```bash
pip install -r requirements/dev.txt   # compiled from requirements/dev.in with pip-compile
pytest -q
```

## Deployment

development_branch → main → deploy

| Branch | Purpose |
|------|--------|
| `main` | **Production** – stable, deployed pipeline |
| `branch_1x` | Active development for version **1.x** |

```bash
gcloud builds submit --config cloudbuild.yaml
```

---

Disclaimer: This project is intended for **internal use only**.
