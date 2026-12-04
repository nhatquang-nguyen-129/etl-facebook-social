import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import date
import pandas as pd

def transform_page_metadata(
    df: pd.DataFrame,
    snapshot_date: date,
) -> pd.DataFrame:
    """
    Transform Facebook Page metadata
    ---
    Principles:
        1. Validate input
        2. Rename Graph API fields to analytical schema
        3. Enforce numeric schema for fan_count / followers_count
        4. Stamp snapshot_date to keep daily follower history
    ---
    Returns:
        1. pandas.DataFrame:
            Facebook Page metadata snapshot records
    """

    if df.empty:

        raise ValueError(
            "❌ [TRANSFORM] Failed to transform Facebook Page metadata due to empty input DataFrame."
        )

    df = df.copy().rename(columns={
        "id": "page_id",
        "name": "page_name",
        "username": "page_username",
        "category": "page_category",
        "link": "page_link",
    })

    for col in ["page_name", "page_username", "page_category", "page_link"]:

        if col not in df.columns:

            df[col] = None

    for col in ["fan_count", "followers_count"]:

        df[col] = (
            pd.to_numeric(df.get(col), errors="coerce").fillna(0).astype("int64")
        )

    df["page_id"] = df["page_id"].astype(str)

    df["snapshot_date"] = snapshot_date

    df = df[[
        "page_id",
        "snapshot_date",
        "page_name",
        "page_username",
        "page_category",
        "page_link",
        "fan_count",
        "followers_count",
    ]].reset_index(drop=True)

    print(
        "✅ [TRANSFORM] Successfully transformed Facebook Page metadata with "
        f"{len(df)} row(s)."
    )

    return df
