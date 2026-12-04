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
import time

from etl.extract_page_metadata import extract_page_metadata
from etl.extract_page_insights import extract_page_insights
from etl.transform_page_metadata import transform_page_metadata
from etl.transform_page_insights import transform_page_insights
from etl.load_page_metadata import load_page_metadata
from etl.load_page_insights import load_page_insights

COMPANY = os.getenv("COMPANY")
PROJECT = os.getenv("PROJECT")
DEPARTMENT = os.getenv("DEPARTMENT")
ACCOUNT = os.getenv("ACCOUNT")

def dags_page_insights(
    *,
    page_access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
    snapshot_date: date,
):
    """
    DAG Orchestration for Facebook Page metadata and insights
    ---
    Principles:
        1. Trigger Facebook Page metadata extraction then load daily snapshot for follower history
        2. Split date range into windows of 30 days due to Graph API since/until limit
        3. Trigger Facebook Page insights extraction for each window with retry
        4. Transform Facebook Page insights into long-format schema
        5. Load transformed Facebook Page insights records into Google BigQuery
    ---
    Returns:
        1. None:
    """

    print(
        "🔄 [DAGS] Trigger to update Facebook Page metadata and insights for page_id "
        f"{page_id} from "
        f"{start_date} to "
        f"{end_date}..."
    )

    # ETL for Facebook Page metadata
    DAGS_METADATA_ATTEMPTS = 3

    for attempt in range(1, DAGS_METADATA_ATTEMPTS + 1):

        try:

        # Extract
            print(
                "🔄 [DAGS] Trigger to extract Facebook Page metadata for page_id "
                f"{page_id} with "
                f"{attempt} attempt(s)..."
            )

            df_page_metadata = extract_page_metadata(
                access_token=page_access_token,
                page_id=page_id,
            )

            break

        except Exception as e:

            retryable = getattr(e, "retryable", False)

            print(
                "⚠️ [DAGS] Failed to trigger Facebook Page metadata extraction for page_id "
                f"{page_id} with "
                f"{attempt}/{DAGS_METADATA_ATTEMPTS} attempt(s) due to "
                f"{e}."
            )

            if not retryable:

                raise RuntimeError(
                    "❌ [DAGS] Failed to trigger Facebook Page metadata extraction for page_id "
                    f"{page_id} due to unexpected error then DAG execution will be suspended."
                ) from e

            if attempt == DAGS_METADATA_ATTEMPTS:

                raise RuntimeError(
                    "❌ [DAGS] Failed to trigger Facebook Page metadata extraction for page_id "
                    f"{page_id} with "
                    f"{attempt}/{DAGS_METADATA_ATTEMPTS} attempt(s) due to exceeded attempt limit then DAG execution will be suspended."
                ) from e

            wait_to_retry = 60 + (attempt - 1) * 30

            print(
                "🔄 [DAGS] Waiting "
                f"{wait_to_retry} second(s) before retrying Facebook Page metadata extraction with "
                f"{attempt}/{DAGS_METADATA_ATTEMPTS} attempt(s)..."
            )

            time.sleep(wait_to_retry)

        # Transform
    df_page_metadata = transform_page_metadata(df_page_metadata, snapshot_date)

    df_page_metadata.insert(0, "account", ACCOUNT)

    df_page_metadata.insert(0, "department", DEPARTMENT)

        # Load
    _page_metadata_direction = (
        f"{PROJECT}."
        f"{COMPANY}_dataset_facebook_social_raw."
        f"{COMPANY}_table_facebook_social_{DEPARTMENT}_{ACCOUNT}_page_metadata"
    )

    print(
        "🔄 [DAGS] Trigger to load Facebook Page metadata with "
        f"{len(df_page_metadata)} row(s) to direction "
        f"{_page_metadata_direction}..."
    )

    load_page_metadata(
        df=df_page_metadata,
        direction=_page_metadata_direction,
    )

    # ETL for Facebook Page insights
    DAGS_INSIGHTS_ATTEMPTS = 3

    DAGS_INSIGHTS_CHUNK_DAYS = 30

    dags_start_date = datetime.strptime(start_date, "%Y-%m-%d").date()

    dags_end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

    while dags_start_date <= dags_end_date:

        dags_split_end_date = min(
            dags_start_date + timedelta(days=DAGS_INSIGHTS_CHUNK_DAYS - 1),
            dags_end_date,
        )

        dags_window_start = dags_start_date.strftime("%Y-%m-%d")

        dags_window_end = dags_split_end_date.strftime("%Y-%m-%d")

        for attempt in range(1, DAGS_INSIGHTS_ATTEMPTS + 1):

            try:

        # Extract
                print(
                    "🔄 [DAGS] Trigger to extract Facebook Page insights for page_id "
                    f"{page_id} from "
                    f"{dags_window_start} to "
                    f"{dags_window_end} with "
                    f"{attempt} attempt(s)..."
                )

                insights = extract_page_insights(
                    access_token=page_access_token,
                    page_id=page_id,
                    start_date=dags_window_start,
                    end_date=dags_window_end,
                )

                if insights.empty:

                    print(
                        "⚠️ [DAGS] Failed to find Facebook Page insights for page_id "
                        f"{page_id} from "
                        f"{dags_window_start} to "
                        f"{dags_window_end} then this window will be skipped."
                    )

                    break

        # Transform
                print(
                    "🔄 [DAGS] Trigger to transform Facebook Page insights for page_id "
                    f"{page_id} with "
                    f"{len(insights)} row(s)..."
                )

                insights = transform_page_insights(insights)

                insights.insert(0, "account", ACCOUNT)

                insights.insert(0, "department", DEPARTMENT)

        # Load
                _page_insights_direction = (
                    f"{PROJECT}."
                    f"{COMPANY}_dataset_facebook_social_raw."
                    f"{COMPANY}_table_facebook_social_{DEPARTMENT}_{ACCOUNT}_page_insights"
                )

                print(
                    "🔄 [DAGS] Trigger to load Facebook Page insights for page_id "
                    f"{page_id} from "
                    f"{dags_window_start} to "
                    f"{dags_window_end} to direction "
                    f"{_page_insights_direction}..."
                )

                load_page_insights(
                    df=insights,
                    direction=_page_insights_direction,
                )

                break

            except Exception as e:

                retryable = getattr(e, "retryable", False)

                print(
                    "⚠️ [DAGS] Failed to trigger Facebook Page insights extraction for page_id "
                    f"{page_id} from "
                    f"{dags_window_start} to "
                    f"{dags_window_end} with "
                    f"{attempt}/{DAGS_INSIGHTS_ATTEMPTS} attempt(s) due to "
                    f"{e}."
                )

                if not retryable:

                    raise RuntimeError(
                        "❌ [DAGS] Failed to trigger Facebook Page insights extraction for page_id "
                        f"{page_id} from "
                        f"{dags_window_start} to "
                        f"{dags_window_end} due to unexpected error then DAG execution will be suspended."
                    ) from e

                if attempt == DAGS_INSIGHTS_ATTEMPTS:

                    raise RuntimeError(
                        "❌ [DAGS] Failed to trigger Facebook Page insights extraction for page_id "
                        f"{page_id} from "
                        f"{dags_window_start} to "
                        f"{dags_window_end} with "
                        f"{attempt}/{DAGS_INSIGHTS_ATTEMPTS} attempt(s) due to exceeded attempt limit then DAG execution will be suspended."
                    ) from e

                wait_to_retry = 60 + (attempt - 1) * 30

                print(
                    "🔄 [DAGS] Waiting "
                    f"{wait_to_retry} second(s) before retrying Facebook Page insights extraction with "
                    f"{attempt}/{DAGS_INSIGHTS_ATTEMPTS} attempt(s)..."
                )

                time.sleep(wait_to_retry)

        dags_start_date = dags_split_end_date + timedelta(days=1)

    print(
        "✅ [DAGS] Successfully updated Facebook Page metadata and insights for page_id "
        f"{page_id}."
    )
