# Backfill for Facebook Social

## Purpose

- Re-extract a historical date range manually with `--start_date` and `--end_date`

- Reuse the same DAG orchestrator as production so backfill and daily runs stay identical

---

## Usage

```bash
export COMPANY=... PROJECT=... DEPARTMENT=... ACCOUNT=...
python backfill/backfill_facebook_social.py --start_date 2026-01-01 --end_date 2026-06-30
```

- Page insights are requested in 30-day windows

- Posts created from `start_date - POST_LOOKBACK_DAYS` to `end_date` are snapshotted with today's `snapshot_date` (Graph API only returns current lifetime values; historical post snapshots cannot be reconstructed)

- All loads are UPSERT then a backfill can be re-run safely
