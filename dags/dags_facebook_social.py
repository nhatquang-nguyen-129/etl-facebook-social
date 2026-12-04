import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo
import time

from etl.extract_page_token import extract_page_token
from dags._dags_page_insights import dags_page_insights
from dags._dags_post_insights import dags_post_insights

from dbt.run import dbt_facebook_social

PROJECT = os.getenv("PROJECT")

def dags_facebook_social(
    *,
    access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
    max_workers: int = 2,
):
    """
    DAG Orchestration for Facebook Social
    ---
    Principles:
        1. Exchange system user access token for Page access token with retry
        2. Submit page-level and post-level DAGs concurrently
        3. Monitor task completion and surface the first failure
        4. Execute dbt models for materialization once after all raw tables are loaded
    ---
    Returns:
        1. None:
    """

    print(
        "🔄 [DAGS] Trigger to update Facebook Social using ThreadPoolExecutor for page_id "
        f"{page_id} from "
        f"{start_date} to "
        f"{end_date} with max_workers "
        f"{max_workers}..."
    )

    # Exchange system user access token for Page access token
    DAGS_TOKEN_ATTEMPTS = 3

    for attempt in range(1, DAGS_TOKEN_ATTEMPTS + 1):

        try:

            page_access_token = extract_page_token(
                access_token=access_token,
                page_id=page_id,
            )

            break

        except Exception as e:

            retryable = getattr(e, "retryable", False)

            print(
                "⚠️ [DAGS] Failed to trigger Facebook Page access token extraction for page_id "
                f"{page_id} with "
                f"{attempt}/{DAGS_TOKEN_ATTEMPTS} attempt(s) due to "
                f"{e}."
            )

            if not retryable:

                raise RuntimeError(
                    "❌ [DAGS] Failed to trigger Facebook Page access token extraction for page_id "
                    f"{page_id} due to unexpected error then DAG execution will be suspended."
                ) from e

            if attempt == DAGS_TOKEN_ATTEMPTS:

                raise RuntimeError(
                    "❌ [DAGS] Failed to trigger Facebook Page access token extraction for page_id "
                    f"{page_id} with "
                    f"{attempt}/{DAGS_TOKEN_ATTEMPTS} attempt(s) due to exceeded attempt limit then DAG execution will be suspended."
                ) from e

            wait_to_retry = 60 + (attempt - 1) * 30

            print(
                "🔄 [DAGS] Waiting "
                f"{wait_to_retry} second(s) before retrying Facebook Page access token extraction with "
                f"{attempt}/{DAGS_TOKEN_ATTEMPTS} attempt(s)..."
            )

            time.sleep(wait_to_retry)

    # Execute page-level and post-level DAGs
    snapshot_date = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()

    with ThreadPoolExecutor(max_workers=max_workers) as executor:

        futures = [
            executor.submit(
                fn,
                page_access_token=page_access_token,
                page_id=page_id,
                start_date=start_date,
                end_date=end_date,
                snapshot_date=snapshot_date,
            )
            for fn in [
                dags_page_insights,
                dags_post_insights,
            ]
        ]

        for future in futures:

            future.result()

    # Materialization with dbt
    print(
        "🔄 [DAGS] Trigger to materialize Facebook Social marts with dbt..."
    )

    dbt_facebook_social(
        google_cloud_project=PROJECT,
        select="tag:mart",
    )
