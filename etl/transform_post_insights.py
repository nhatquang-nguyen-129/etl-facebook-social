import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import date
import pandas as pd

from etl._transform_utils import normalize_insight_value

_COUNT_METRICS = [
    "reactions_total",
    "comments_total",
    "shares_total",
]

def transform_post_insights(
    *,
    df_insights: pd.DataFrame,
    df_post_metadata: pd.DataFrame,
    snapshot_date: date,
) -> pd.DataFrame:
    """
    Transform Facebook Page post insights snapshot
    ---
    Principles:
        1. Normalize lifetime insights values into value + value_breakdown
        2. Unpivot reactions / comments / shares total counts from post metadata into metrics
        3. Union both sources into long-format records
        4. Stamp snapshot_date (lifetime metrics change over time then stored as daily snapshot)
    ---
    Returns:
        1. pandas.DataFrame:
            Long-format Facebook Page post insights snapshot records
            (page_id, post_id, snapshot_date, metric, value, value_breakdown)
    """

    frames = []

    # Insights metrics
    if df_insights is not None and not df_insights.empty:

        insights = df_insights[["page_id", "post_id", "metric", "value"]].copy()

        normalized = insights["value"].map(normalize_insight_value)

        insights["value"] = normalized.map(lambda x: x[0])

        insights["value_breakdown"] = normalized.map(lambda x: x[1])

        frames.append(insights)

    # Count metrics from post metadata
    if df_post_metadata is not None and not df_post_metadata.empty:

        available = [c for c in _COUNT_METRICS if c in df_post_metadata.columns]

        if available:

            counts = df_post_metadata.melt(
                id_vars=["page_id", "post_id"],
                value_vars=available,
                var_name="metric",
                value_name="value",
            )

            counts["value"] = pd.to_numeric(counts["value"], errors="coerce").fillna(0)

            counts["value_breakdown"] = None

            frames.append(counts)

    if not frames:

        raise ValueError(
            "❌ [TRANSFORM] Failed to transform Facebook Page post insights due to empty input DataFrame(s)."
        )

    df = pd.concat(frames, ignore_index=True)

    df["page_id"] = df["page_id"].astype(str)

    df["post_id"] = df["post_id"].astype(str)

    df["metric"] = df["metric"].astype(str)

    df["value"] = df["value"].astype("float64")

    df["value_breakdown"] = df["value_breakdown"].astype("object")

    df["snapshot_date"] = snapshot_date

    df = df[[
        "page_id",
        "post_id",
        "snapshot_date",
        "metric",
        "value",
        "value_breakdown",
    ]].drop_duplicates(subset=["post_id", "metric"], keep="last").reset_index(drop=True)

    print(
        "✅ [TRANSFORM] Successfully transformed Facebook Page post insights with "
        f"{len(df)} row(s)."
    )

    return df
