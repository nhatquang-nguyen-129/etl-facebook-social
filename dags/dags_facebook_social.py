import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from etl.extract_page_metadata import extract_page_access_token
from dags._dags_page_insights import dags_page_insights
from dags._dags_post_insights import dags_post_insights
from dags._utils import run_with_retry

from dbt.run import dbt_facebook_social

PROJECT = os.getenv("PROJECT")

ICT = ZoneInfo("Asia/Ho_Chi_Minh")

def dags_facebook_social(
    *,
    access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
    max_workers: int = 2,
):
    """
    DAG Orchestration for Facebook Social (Page organic)
    ---
    Principles:
        1. Exchange system user access token for Page access token
        2. Submit page-level and post-level DAGs concurrently
        3. Wait for all DAGs then surface the first failure
        4. Materialize mart models with dbt once after all raw tables are loaded
    ---
    Returns:
        None
    """

    print(
        "🔄 [DAGS] Trigger to update Facebook Social using ThreadPoolExecutor for page_id "
        f"{page_id} from "
        f"{start_date} to "
        f"{end_date} with max_workers "
        f"{max_workers}..."
    )

    page_access_token = run_with_retry(
        lambda: extract_page_access_token(
            access_token=access_token,
            page_id=page_id,
        ),
        label=f"Facebook Page access token extraction for page_id {page_id}",
    )

    snapshot_date = datetime.now(ICT).date()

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
