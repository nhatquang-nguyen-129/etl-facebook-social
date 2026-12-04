import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import date

from etl.extract_page_metadata import extract_page_metadata
from etl.extract_page_insights import extract_page_insights
from etl.transform_page_metadata import transform_page_metadata
from etl.transform_page_insights import transform_page_insights
from etl.load_page_metadata import load_page_metadata
from etl.load_page_insights import load_page_insights

from dags._utils import (
    raw_direction,
    enrich_context,
    split_date_range,
    run_with_retry,
)

# Graph API limits since/until range per request for daily insights
PAGE_INSIGHTS_CHUNK_DAYS = 30

def dags_page_insights(
    *,
    page_access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
    snapshot_date: date,
):
    """
    DAG Orchestration for Facebook Page metadata & insights
    ---
    Principles:
        1. Extract, transform and load Page metadata snapshot (daily follower history)
        2. Split date range into windows of PAGE_INSIGHTS_CHUNK_DAYS days
        3. Extract, transform and load Page insights for each window with retry
    ---
    Returns:
        None
    """

    print(
        "🔄 [DAGS] Trigger to update Facebook Page metadata & insights for page_id "
        f"{page_id} from "
        f"{start_date} to "
        f"{end_date}..."
    )

    # ETL for Facebook Page metadata
    df_page_metadata = run_with_retry(
        lambda: extract_page_metadata(
            access_token=page_access_token,
            page_id=page_id,
        ),
        label=f"Facebook Page metadata extraction for page_id {page_id}",
    )

    df_page_metadata = transform_page_metadata(df_page_metadata, snapshot_date)

    load_page_metadata(
        df=enrich_context(df_page_metadata),
        direction=raw_direction("page_metadata"),
    )

    # ETL for Facebook Page insights
    for window_start, window_end in split_date_range(
        start_date,
        end_date,
        PAGE_INSIGHTS_CHUNK_DAYS,
    ):

        df_page_insights = run_with_retry(
            lambda: extract_page_insights(
                access_token=page_access_token,
                page_id=page_id,
                start_date=window_start,
                end_date=window_end,
            ),
            label=(
                f"Facebook Page insights extraction for page_id {page_id} from "
                f"{window_start} to {window_end}"
            ),
        )

        if df_page_insights.empty:

            print(
                "⚠️ [DAGS] No Facebook Page insights returned for page_id "
                f"{page_id} from {window_start} to {window_end} then this window will be skipped."
            )

            continue

        df_page_insights = transform_page_insights(df_page_insights)

        load_page_insights(
            df=enrich_context(df_page_insights),
            direction=raw_direction("page_insights"),
        )

    print(
        "✅ [DAGS] Successfully updated Facebook Page metadata & insights for page_id "
        f"{page_id}."
    )
