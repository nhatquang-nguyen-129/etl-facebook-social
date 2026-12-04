import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import date
import pandas as pd
import time

from etl.extract_post_metadata import extract_post_metadata
from etl.extract_post_insights import extract_post_insights
from etl.transform_post_metadata import transform_post_metadata
from etl.transform_post_insights import transform_post_insights
from etl.load_post_metadata import load_post_metadata
from etl.load_post_insights import load_post_insights

from dags._utils import (
    raw_direction,
    enrich_context,
    shift_date,
    run_with_retry,
)

# Post lifetime metrics keep changing after publishing then refresh posts created in the last N days
POST_LOOKBACK_DAYS = int(os.getenv("POST_LOOKBACK_DAYS", "28"))

DAGS_POST_INSIGHTS_ATTEMPTS = 3

def dags_post_insights(
    *,
    page_access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
    snapshot_date: date,
):
    """
    DAG Orchestration for Facebook Page post metadata & insights
    ---
    Principles:
        1. Extend start_date backwards by POST_LOOKBACK_DAYS to refresh recent posts
        2. Extract, transform and load post metadata (latest state, upsert by post_id)
        3. Extract post insights per post_id with failed post_id retry
        4. Transform insights + engagement counts into daily snapshot and load
    ---
    Returns:
        None
    """

    post_start_date = shift_date(start_date, -POST_LOOKBACK_DAYS)

    print(
        "🔄 [DAGS] Trigger to update Facebook Page post metadata & insights for page_id "
        f"{page_id} with posts created from "
        f"{post_start_date} to "
        f"{end_date}..."
    )

    # ETL for Facebook Page post metadata
    df_post_metadata_raw = run_with_retry(
        lambda: extract_post_metadata(
            access_token=page_access_token,
            page_id=page_id,
            start_date=post_start_date,
            end_date=end_date,
        ),
        label=f"Facebook Page post metadata extraction for page_id {page_id}",
    )

    if df_post_metadata_raw.empty:

        print(
            "⚠️ [DAGS] No Facebook Page post found for page_id "
            f"{page_id} from {post_start_date} to {end_date} then post DAG execution will be suspended."
        )

        return

    df_post_metadata = transform_post_metadata(df_post_metadata_raw)

    load_post_metadata(
        df=enrich_context(df_post_metadata),
        direction=raw_direction("post_metadata"),
    )

    # ETL for Facebook Page post insights
    remaining_post_ids = df_post_metadata["post_id"].tolist()

    dfs_post_insights = []

    for attempt in range(1, DAGS_POST_INSIGHTS_ATTEMPTS + 1):

        df_post_insights = extract_post_insights(
            access_token=page_access_token,
            page_id=page_id,
            post_ids=remaining_post_ids,
        )

        if not df_post_insights.empty:

            dfs_post_insights.append(df_post_insights)

        failed_post_ids = df_post_insights.attrs.get("failed_post_ids", [])

        retryable = df_post_insights.attrs.get("retryable", False)

        if not failed_post_ids:

            break

        if not retryable or attempt == DAGS_POST_INSIGHTS_ATTEMPTS:

            print(
                "❌ [DAGS] Failed to extract Facebook Page post insights for "
                f"{len(failed_post_ids)} post_id(s) after "
                f"{attempt}/{DAGS_POST_INSIGHTS_ATTEMPTS} attempt(s) then these post(s) will keep engagement counts only."
            )

            break

        remaining_post_ids = failed_post_ids

        wait_to_retry = 60 + (attempt - 1) * 30

        print(
            "🔄 [DAGS] Waiting "
            f"{wait_to_retry} second(s) before retrying Facebook Page post insights extraction for "
            f"{len(remaining_post_ids)} post_id(s)..."
        )

        time.sleep(wait_to_retry)

    df_insights = (
        pd.concat(dfs_post_insights, ignore_index=True)
        if dfs_post_insights
        else pd.DataFrame(columns=["page_id", "post_id", "metric", "value"])
    )

    df_post_snapshot = transform_post_insights(
        df_insights=df_insights,
        df_post_metadata=df_post_metadata_raw,
        snapshot_date=snapshot_date,
    )

    load_post_insights(
        df=enrich_context(df_post_snapshot),
        direction=raw_direction("post_insights"),
    )

    print(
        "✅ [DAGS] Successfully updated Facebook Page post metadata & insights for page_id "
        f"{page_id} with "
        f"{len(df_post_metadata)} post(s)."
    )
