import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd

from etl._transform_utils import normalize_insight_value

def transform_page_insights(
    df: pd.DataFrame
) -> pd.DataFrame:
    """
    Transform Facebook Page insights
    ---
    Principles:
        1. Validate input
        2. Resolve date from end_time (Graph API daily values end at the following day boundary)
        3. Normalize numeric / dict values into value + value_breakdown
        4. Derive year and month dimensions
        5. Drop raw columns
    ---
    Returns:
        1. pandas.DataFrame:
            Long-format Facebook Page insights records
            (page_id, date, metric, value, value_breakdown, year, month)
    """

    print(
        "🔄 [TRANSFORM] Validating column(s) for "
        f"{len(df)} row(s) of Facebook Page insights..."
    )

    if df.empty:

        raise ValueError(
            "❌ [TRANSFORM] Failed to validate column(s) for Facebook Page insights due to empty input DataFrame."
        )

    required_cols = {"page_id", "metric", "end_time", "value"}

    missing_cols = required_cols - set(df.columns)

    if missing_cols:

        raise ValueError(
            "❌ [TRANSFORM] Failed to transform Facebook Page insights due to missing required column(s) "
            f"{sorted(missing_cols)}"
        )

    df = df.copy()

    # Resolve date dimension
    end_time = pd.to_datetime(df["end_time"], errors="coerce", utc=True)

    df["date"] = (end_time - pd.Timedelta(days=1)).dt.date

    df = df[df["date"].notna()]

    # Normalize values
    normalized = df["value"].map(normalize_insight_value)

    df["value"] = normalized.map(lambda x: x[0]).astype("float64")

    df["value_breakdown"] = normalized.map(lambda x: x[1]).astype("object")

    # Normalize identifiers & dimensions
    df["page_id"] = df["page_id"].astype(str)

    df["metric"] = df["metric"].astype(str)

    df["year"] = pd.to_datetime(df["date"]).dt.year.astype("int64")

    df["month"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m")

    df = df[[
        "page_id",
        "date",
        "metric",
        "value",
        "value_breakdown",
        "year",
        "month",
    ]].reset_index(drop=True)

    print(
        "✅ [TRANSFORM] Successfully transformed Facebook Page insights with "
        f"{len(df)} row(s)."
    )

    return df
