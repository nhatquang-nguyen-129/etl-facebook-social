import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import (
    date,
    datetime,
    timedelta
)
import pandas as pd
import time

from etl.extract_post_metadata import extract_post_metadata
from etl.extract_post_insights import extract_post_insights
from etl.transform_post_metadata import transform_post_metadata
from etl.transform_post_insights import transform_post_insights
from etl.load_post_metadata import load_post_metadata
from etl.load_post_insights import load_post_insights

COMPANY = os.getenv("COMPANY")
PROJECT = os.getenv("PROJECT")
DEPARTMENT = os.getenv("DEPARTMENT")
ACCOUNT = os.getenv("ACCOUNT")
POST_LOOKBACK_DAYS = int(os.getenv("POST_LOOKBACK_DAYS", "28"))

def dags_post_insights(
    *,
    page_access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
    snapshot_date: date,
):
    """
    DAG Orchestration for Facebook Page post metadata and insights
    ---
    Principles:
        1. Extend start_date backwards by POST_LOOKBACK_DAYS to refresh lifetime metrics of recent posts
        2. Trigger Facebook Page post metadata extraction then load latest state by post_id
        3. Trigger Facebook Page post insights extraction with failed post_id retry
        4. Transform post insights and engagement counts into daily snapshot
        5. Load transformed Facebook Page post insights snapshot into Google BigQuery
    ---
    Returns:
        1. None:
    """

    post_start_date = (
        datetime.strptime(start_date, "%Y-%m-%d").date() - timedelta(days=POST_LOOKBACK_DAYS)
    ).strftime("%Y-%m-%d")

    print(
        "🔄 [DAGS] Trigger to update Facebook Page post metadata and insights for page_id "
        f"{page_id} with posts created from "
        f"{post_start_date} to "
        f"{end_date}..."
    )

    # ETL for Facebook Page post metadata
    DAGS_METADATA_ATTEMPTS = 3

    for attempt in range(1, DAGS_METADATA_ATTEMPTS + 1):

        try:

        # Extract
            print(
                "🔄 [DAGS] Trigger to extract Facebook Page post metadata for page_id "
                f"{page_id} with "
                f"{attempt} attempt(s)..."
            )

            df_post_metadata_raw = extract_post_metadata(
                access_token=page_access_token,
                page_id=page_id,
                start_date=post_start_date,
                end_date=end_date,
            )

            break

        except Exception as e:

            retryable = getattr(e, "retryable", False)

            print(
                "⚠️ [DAGS] Failed to trigger Facebook Page post metadata extraction for page_id "
                f"{page_id} with "
                f"{attempt}/{DAGS_METADATA_ATTEMPTS} attempt(s) due to "
                f"{e}."
            )

            if not retryable:

                raise RuntimeError(
                    "❌ [DAGS] Failed to trigger Facebook Page post metadata extraction for page_id "
                    f"{page_id} due to unexpected error then DAG execution will be suspended."
                ) from e

            if attempt == DAGS_METADATA_ATTEMPTS:

                raise RuntimeError(
                    "❌ [DAGS] Failed to trigger Facebook Page post metadata extraction for page_id "
                    f"{page_id} with "
                    f"{attempt}/{DAGS_METADATA_ATTEMPTS} attempt(s) due to exceeded attempt limit then DAG execution will be suspended."
                ) from e

            wait_to_retry = 60 + (attempt - 1) * 30

            print(
                "🔄 [DAGS] Waiting "
                f"{wait_to_retry} second(s) before retrying Facebook Page post metadata extraction with "
                f"{attempt}/{DAGS_METADATA_ATTEMPTS} attempt(s)..."
            )

            time.sleep(wait_to_retry)

    if df_post_metadata_raw.empty:

        print(
            "⚠️ [DAGS] Failed to find Facebook Page post for page_id "
            f"{page_id} from "
            f"{post_start_date} to "
            f"{end_date} then DAG execution will be suspended."
        )

        return

        # Transform
    df_post_metadata = transform_post_metadata(df_post_metadata_raw)

    df_post_metadata.insert(0, "account", ACCOUNT)

    df_post_metadata.insert(0, "department", DEPARTMENT)

        # Load
    _post_metadata_direction = (
        f"{PROJECT}."
        f"{COMPANY}_dataset_facebook_social_raw."
        f"{COMPANY}_table_facebook_social_{DEPARTMENT}_{ACCOUNT}_post_metadata"
    )

    print(
        "🔄 [DAGS] Trigger to load Facebook Page post metadata with "
        f"{len(df_post_metadata)} row(s) to direction "
        f"{_post_metadata_direction}..."
    )

    load_post_metadata(
        df=df_post_metadata,
        direction=_post_metadata_direction,
    )

    # ETL for Facebook Page post insights
    DAGS_INSIGHTS_ATTEMPTS = 3

    remaining_post_ids = df_post_metadata["post_id"].tolist()

    dfs_post_insights = []

    for attempt in range(1, DAGS_INSIGHTS_ATTEMPTS + 1):

        # Extract
        print(
            "🔄 [DAGS] Trigger to extract Facebook Page post insights for page_id "
            f"{page_id} with "
            f"{len(remaining_post_ids)} post_id(s) with "
            f"{attempt}/{DAGS_INSIGHTS_ATTEMPTS} attempt(s)..."
        )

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

            print(
                "✅ [DAGS] Successfully triggered to extract Facebook Page post insights for page_id "
                f"{page_id} with "
                f"{len(remaining_post_ids)} post_id(s)."
            )

            break

        if not retryable:

            print(
                "❌ [DAGS] Failed to trigger Facebook Page post insights extraction for "
                f"{len(failed_post_ids)} post_id(s) due to unexpected non-retryable error then these post(s) will keep engagement counts only."
            )

            break

        if attempt == DAGS_INSIGHTS_ATTEMPTS:

            print(
                "❌ [DAGS] Failed to trigger Facebook Page post insights extraction for "
                f"{len(failed_post_ids)} post_id(s) due to exceeded attempt limit then these post(s) will keep engagement counts only."
            )

            break

        remaining_post_ids = failed_post_ids

        wait_to_retry = 60 + (attempt - 1) * 30

        print(
            "🔄 [DAGS] Waiting "
            f"{wait_to_retry} second(s) before retrying Facebook Page post insights extraction with "
            f"{attempt}/{DAGS_INSIGHTS_ATTEMPTS} attempt(s)..."
        )

        time.sleep(wait_to_retry)

    df_insights = (
        pd.concat(dfs_post_insights, ignore_index=True)
        if dfs_post_insights
        else pd.DataFrame(columns=["page_id", "post_id", "metric", "value"])
    )

        # Transform
    print(
        "🔄 [DAGS] Trigger to transform Facebook Page post insights with "
        f"{len(df_insights)} row(s)..."
    )

    df_post_snapshot = transform_post_insights(
        df_insights=df_insights,
        df_post_metadata=df_post_metadata_raw,
        snapshot_date=snapshot_date,
    )

    df_post_snapshot.insert(0, "account", ACCOUNT)

    df_post_snapshot.insert(0, "department", DEPARTMENT)

        # Load
    _post_insights_direction = (
        f"{PROJECT}."
        f"{COMPANY}_dataset_facebook_social_raw."
        f"{COMPANY}_table_facebook_social_{DEPARTMENT}_{ACCOUNT}_post_insights"
    )

    print(
        "🔄 [DAGS] Trigger to load Facebook Page post insights with "
        f"{len(df_post_snapshot)} row(s) to direction "
        f"{_post_insights_direction}..."
    )

    load_post_insights(
        df=df_post_snapshot,
        direction=_post_insights_direction,
    )

    print(
        "✅ [DAGS] Successfully updated Facebook Page post metadata and insights for page_id "
        f"{page_id} with "
        f"{len(df_post_metadata)} post(s)."
    )
