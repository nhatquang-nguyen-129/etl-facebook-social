import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd
import time

from facebook_business.adobjects.pagepost import PagePost

from etl._facebook_client import (
    init_facebook_api,
    classify_facebook_error,
    is_invalid_metric_error,
)

# Meta deprecates Post Insights metrics regularly
# Verify against the Graph API version in use before adding / removing metrics
POST_INSIGHTS_METRICS = [
    "post_impressions_unique",
    "post_impressions",
    "post_clicks",
    "post_reactions_by_type_total",
    "post_video_views",
]

def _fetch_post_insights(
    *,
    post: PagePost,
    metrics: list[str],
) -> list[dict]:

    cursor = post.get_insights(
        params={
            "metric": ",".join(metrics),
            "period": "lifetime",
        }
    )

    rows = []

    for insight in cursor:

        insight = dict(insight)

        values = insight.get("values") or [{}]

        rows.append({
            "metric": insight.get("name"),
            "value": values[0].get("value"),
        })

    return rows

def extract_post_insights(
    *,
    access_token: str,
    page_id: str,
    post_ids: list[str],
    metrics: list[str] | None = None,
    cooldown: float = 0.2,
) -> pd.DataFrame:
    """
    Extract Facebook Page post insights (lifetime)
    ---
    Principles:
        1. Initialize Graph API client with page access token
        2. Make API call for PagePost(post_id).get_insights for each post_id
        3. Skip deprecated metrics (error 100) and remember them for remaining posts
        4. Collect failed post_id(s) with retryable flag for orchestration-level retry
        5. Enforce List[dict] to long-format DataFrame (post_id, metric, value)
    ---
    Returns:
        1. pandas.DataFrame:
            Long-format Facebook Page post insights records with
            `failed_post_ids` and `retryable` attributes
    """

    metrics = list(metrics or POST_INSIGHTS_METRICS)

    if not post_ids:

        print(
            "⚠️ [EXTRACT] Failed to extract Facebook Page post insights for page_id "
            f"{page_id} due to no input post_ids then extraction will be suspended."
        )

        df = pd.DataFrame(columns=["page_id", "post_id", "metric", "value"])

        df.attrs["failed_post_ids"] = []

        df.attrs["retryable"] = False

        return df

    context = f"Facebook Page post insights for page_id {page_id}"

    api = init_facebook_api(access_token=access_token, context=context)

    print(
        f"🔍 [EXTRACT] Extracting {context} for "
        f"{len(post_ids)} post_id(s) with "
        f"{len(metrics)} metric(s)..."
    )

    rows = []

    failed_post_ids = []

    retryable = True

    for post_id in post_ids:

        post = PagePost(post_id, api=api)

        try:

            try:

                post_rows = _fetch_post_insights(post=post, metrics=metrics)

            except Exception as e:

                if not is_invalid_metric_error(e):

                    raise

                post_rows = []

                for metric in list(metrics):

                    try:

                        post_rows.extend(
                            _fetch_post_insights(post=post, metrics=[metric])
                        )

                    except Exception as metric_error:

                        if not is_invalid_metric_error(metric_error):

                            raise

                        metrics.remove(metric)

                        print(
                            "⚠️ [EXTRACT] Skipped deprecated or unsupported Post Insights metric "
                            f"{metric} for remaining post(s)."
                        )

            for row in post_rows:

                rows.append({"post_id": post_id, **row})

        except Exception as e:

            error = classify_facebook_error(e, f"{context} with post_id {post_id}")

            print(str(error))

            failed_post_ids.append(post_id)

            retryable = retryable and getattr(error, "retryable", False)

        time.sleep(cooldown)

    df = pd.DataFrame(rows, columns=["post_id", "metric", "value"])

    df.insert(0, "page_id", str(page_id))

    df.attrs["failed_post_ids"] = failed_post_ids

    df.attrs["retryable"] = retryable if failed_post_ids else False

    print(
        f"✅ [EXTRACT] Successfully extracted {context} with "
        f"{len(post_ids) - len(failed_post_ids)}/{len(post_ids)} post(s) and "
        f"{len(df)} row(s)."
    )

    return df
