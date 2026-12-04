import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd
import re

_HASHTAG_PATTERN = re.compile(r"#(\w+)", flags=re.UNICODE)

def _extract_hashtags(message) -> str | None:

    if not isinstance(message, str) or not message:

        return None

    hashtags = sorted({tag.lower() for tag in _HASHTAG_PATTERN.findall(message)})

    return ",".join(hashtags) if hashtags else None

def transform_post_metadata(
    df: pd.DataFrame
) -> pd.DataFrame:
    """
    Transform Facebook Page post metadata
    ---
    Principles:
        1. Validate input
        2. Normalize created_time / updated_time into UTC timestamp
        3. Extract lowercase hashtags from message (used for campaign tagging rules)
        4. Drop engagement counts (loaded as post insights snapshot instead)
    ---
    Returns:
        1. pandas.DataFrame:
            Facebook Page post metadata records
    """

    if df.empty:

        raise ValueError(
            "❌ [TRANSFORM] Failed to transform Facebook Page post metadata due to empty input DataFrame."
        )

    required_cols = {"page_id", "post_id", "created_time"}

    missing_cols = required_cols - set(df.columns)

    if missing_cols:

        raise ValueError(
            "❌ [TRANSFORM] Failed to transform Facebook Page post metadata due to missing required column(s) "
            f"{sorted(missing_cols)}"
        )

    df = df.copy()

    for col in ["created_time", "updated_time"]:

        df[col] = pd.to_datetime(df.get(col), errors="coerce", utc=True)

    df["page_id"] = df["page_id"].astype(str)

    df["post_id"] = df["post_id"].astype(str)

    df["hashtags"] = df.get("message").map(_extract_hashtags)

    for col in ["message", "permalink_url", "full_picture", "status_type", "is_published"]:

        if col not in df.columns:

            df[col] = None

    df["is_published"] = df["is_published"].astype("boolean")

    df = df[[
        "page_id",
        "post_id",
        "created_time",
        "updated_time",
        "message",
        "hashtags",
        "permalink_url",
        "full_picture",
        "status_type",
        "is_published",
    ]].drop_duplicates(subset=["post_id"]).reset_index(drop=True)

    print(
        "✅ [TRANSFORM] Successfully transformed Facebook Page post metadata with "
        f"{len(df)} row(s)."
    )

    return df
