import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd

from plugins.google_bigquery import internalGoogleBigqueryLoader

def load_post_insights(
    *,
    df: pd.DataFrame,
    direction: str,
) -> None:
    """
    Load Facebook Page post insights
    ---
    Principles:
        1. Validate input DataFrame
        2. Validate output direction for Google BigQuery
        3. Set primary key(s) to ["post_id", "snapshot_date", "metric"]
        4. Use UPSERT mode with parameterized query for deduplication
        5. Make internalGoogleBigQueryLoader API call
    ---
    Returns:
        None
    """

    if df.empty:

        print(
            "⚠️ [LOADER] Failed to load Facebook Page post insights due to no input DataFrame then loading will be suspended."
        )

        return

    print(
        "🔄 [LOADER] Loading Facebook Page post insights with "
        f"{len(df)} row(s) to Google BigQuery table "
        f"{direction}..."
    )

    loader = internalGoogleBigqueryLoader()

    loader.load(
        df=df,
        direction=direction,
        mode="upsert",
        keys=["post_id", "snapshot_date", "metric"],
        partition={
            "field": "snapshot_date"
        },
        cluster=[
            "page_id",
            "post_id"
        ],
    )
