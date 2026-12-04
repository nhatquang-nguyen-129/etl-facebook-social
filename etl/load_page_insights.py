import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd

from plugins.google_bigquery import internalGoogleBigqueryLoader

def load_page_insights(
    *,
    df: pd.DataFrame,
    direction: str,
) -> None:
    """
    Load Facebook Page insights
    ---
    Principles:
        1. Validate input DataFrame
        2. Validate output direction for Google BigQuery
        3. Set primary key(s) to ["page_id", "date", "metric"]
        4. Use UPSERT mode with parameterized query for deduplication
        5. Make internalGoogleBigQueryLoader API call
    ---
    Returns:
        None
    """

    if df.empty:

        print(
            "⚠️ [LOADER] Failed to load Facebook Page insights due to no input DataFrame then loading will be suspended."
        )

        return

    print(
        "🔄 [LOADER] Loading Facebook Page insights with "
        f"{len(df)} row(s) to Google BigQuery table "
        f"{direction}..."
    )

    loader = internalGoogleBigqueryLoader()

    loader.load(
        df=df,
        direction=direction,
        mode="upsert",
        keys=["page_id", "date", "metric"],
        partition={
            "field": "date"
        },
        cluster=[
            "page_id",
            "metric"
        ],
    )
