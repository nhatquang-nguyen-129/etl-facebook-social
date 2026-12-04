import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import (
    datetime,
    timedelta
)
import pandas as pd

from facebook_business.adobjects.page import Page

from etl._facebook_client import (
    init_facebook_api,
    classify_facebook_error,
    is_invalid_metric_error,
)

# Meta deprecates Page Insights metrics regularly
# Verify against the Graph API version in use before adding / removing metrics
# Invalid metrics are skipped with warning instead of failing the whole job
PAGE_INSIGHTS_METRICS = [
    "page_follows",
    "page_daily_follows_unique",
    "page_daily_unfollows_unique",
    "page_impressions_unique",
    "page_post_engagements",
    "page_views_total",
    "page_video_views",
    "page_media_view",
]

def _fetch_page_insights(
    *,
    page: Page,
    metrics: list[str],
    since: str,
    until: str,
) -> list[dict]:

    cursor = page.get_insights(
        params={
            "metric": ",".join(metrics),
            "period": "day",
            "since": since,
            "until": until,
        }
    )

    rows = []

    for insight in cursor:

        insight = dict(insight)

        for item in insight.get("values", []):

            rows.append({
                "metric": insight.get("name"),
                "period": insight.get("period"),
                "end_time": item.get("end_time"),
                "value": item.get("value"),
            })

    return rows

def extract_page_insights(
    *,
    access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
    metrics: list[str] | None = None,
) -> pd.DataFrame:
    """
    Extract Facebook Page insights
    ---
    Principles:
        1. Initialize Graph API client with page access token
        2. Make API call for Page(page_id).get_insights with period=day
        3. Graph API `until` is exclusive then shift end_date by 1 day
        4. Fallback to metric-by-metric requests when a metric is deprecated (error 100)
        5. Enforce List[dict] to long-format DataFrame (metric, end_time, value)
    ---
    Returns:
        1. pandas.DataFrame:
            Long-format Facebook Page insights records
    """

    metrics = metrics or PAGE_INSIGHTS_METRICS

    context = (
        f"Facebook Page insights for page_id {page_id} from "
        f"{start_date} to {end_date}"
    )

    api = init_facebook_api(access_token=access_token, context=context)

    page = Page(page_id, api=api)

    until = (
        datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
    ).strftime("%Y-%m-%d")

    try:

        print(
            f"🔍 [EXTRACT] Extracting {context} with "
            f"{len(metrics)} metric(s)..."
        )

        try:

            rows = _fetch_page_insights(
                page=page,
                metrics=metrics,
                since=start_date,
                until=until,
            )

        except Exception as e:

            if not is_invalid_metric_error(e):

                raise

            print(
                "⚠️ [EXTRACT] Detected invalid metric(s) in batch request for "
                f"{context} then falling back to metric-by-metric requests..."
            )

            rows = []

            for metric in metrics:

                try:

                    rows.extend(
                        _fetch_page_insights(
                            page=page,
                            metrics=[metric],
                            since=start_date,
                            until=until,
                        )
                    )

                except Exception as metric_error:

                    if not is_invalid_metric_error(metric_error):

                        raise

                    print(
                        "⚠️ [EXTRACT] Skipped deprecated or unsupported Page Insights metric "
                        f"{metric} for page_id {page_id}."
                    )

        df = pd.DataFrame(rows, columns=["metric", "period", "end_time", "value"])

        df.insert(0, "page_id", str(page_id))

        print(
            f"✅ [EXTRACT] Successfully extracted {context} with "
            f"{len(df)} row(s)."
        )

        return df

    except Exception as e:

        raise classify_facebook_error(e, context) from e
