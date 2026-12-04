import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import (
    datetime,
    timedelta
)
import pandas as pd

from facebook_business.api import FacebookAdsApi
from facebook_business.session import FacebookSession
from facebook_business.adobjects.page import Page
from facebook_business.exceptions import FacebookRequestError

def extract_page_insights(
    access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """
    Extract Facebook Page insights
    ---
    Principles:
        1. Initialize Facebook Graph API client with Page access token
        2. Make API call for Page(page_id).get_insights endpoint (period=day)
        3. Shift end_date by 1 day because Graph API `until` is exclusive
        4. Fallback to metric-by-metric API calls then skip deprecated metrics (error 100)
        5. Enforce List[dict] to long-format DataFrame
    ---
    Returns:
        1. pandas.DataFrame:
            Long-format Facebook Page insights records (page_id, metric, period, end_time, value)
    """

    # Initialize Facebook Graph API client
    try:

        print(
            "🔍 [EXTRACT] Initializing Facebook Graph API client for page_id "
            f"{page_id}..."
        )

        page_insights_session = FacebookSession(
            access_token=access_token,
            timeout=180,
        )

        page_insights_api = FacebookAdsApi(
            page_insights_session,
            api_version=os.getenv("API_VERSION") or None,
        )

        print(
            "✅ [EXTRACT] Successfully initialized Facebook Graph API client for page_id "
            f"{page_id}."
        )

    except Exception as e:

        error = RuntimeError(
            "❌ [EXTRACT] Failed to initialize Facebook Graph API client for page_id "
            f"{page_id} due to "
            f"{e}."
        )

        error.retryable = False

        raise error from e

    # Make Facebook Graph API call for Page insights
    # Meta deprecates Page Insights metrics regularly then verify against the Graph API version in use
    # Keep in sync with vars.page_metrics in dbt/dbt_project.yml
    metrics = [
        "page_follows",
        "page_daily_follows_unique",
        "page_daily_unfollows_unique",
        "page_impressions_unique",
        "page_post_engagements",
        "page_views_total",
        "page_video_views",
        "page_media_view",
    ]

    until = (
        datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
    ).strftime("%Y-%m-%d")

    try:

        print(
            "🔍 [EXTRACT] Extracting Facebook Page insights for page_id "
            f"{page_id} from "
            f"{start_date} to "
            f"{end_date} with "
            f"{len(metrics)} metric(s)..."
        )

        page = Page(
            page_id,
            api=page_insights_api,
        )

        try:

            insights = list(
                page.get_insights(
                    params={
                        "metric": ",".join(metrics),
                        "period": "day",
                        "since": start_date,
                        "until": until,
                    }
                )
            )

        except FacebookRequestError as e:

            if e.api_error_code() != 100:

                raise

            print(
                "⚠️ [EXTRACT] Detected deprecated or unsupported metric(s) for page_id "
                f"{page_id} then falling back to metric-by-metric API calls..."
            )

            insights = []

            for metric in metrics:

                try:

                    insights.extend(
                        page.get_insights(
                            params={
                                "metric": metric,
                                "period": "day",
                                "since": start_date,
                                "until": until,
                            }
                        )
                    )

                except FacebookRequestError as metric_error:

                    if metric_error.api_error_code() != 100:

                        raise

                    print(
                        "⚠️ [EXTRACT] Skipped deprecated or unsupported Facebook Page insights metric "
                        f"{metric} for page_id "
                        f"{page_id}."
                    )

        rows = []

        for insight in insights:

            insight = dict(insight)

            for item in insight.get("values", []):

                rows.append({
                    "page_id": str(page_id),
                    "metric": insight.get("name"),
                    "period": insight.get("period"),
                    "end_time": item.get("end_time"),
                    "value": item.get("value"),
                })

        df = pd.DataFrame(
            rows,
            columns=[
                "page_id",
                "metric",
                "period",
                "end_time",
                "value",
            ],
        )

        print(
            "✅ [EXTRACT] Successfully extracted Facebook Page insights with "
            f"{len(df)} row(s) for page_id "
            f"{page_id} from "
            f"{start_date} to "
            f"{end_date}."
        )

        return df

    except FacebookRequestError as e:

        api_error_code = None

        http_status = None

        try:

            api_error_code = e.api_error_code()

            http_status = e.http_status()

        except Exception:

            pass

        # Expired token
        if api_error_code == 190:

            error = RuntimeError(
                "❌ [EXTRACT] Failed to extract Facebook Page insights for page_id "
                f"{page_id} due to expired or invalid access token then manual re-authentication is required."
            )

            error.retryable = False

            raise error from e

        # Retryable API error
        if (
            (http_status and http_status >= 500)
            or api_error_code in {
                1,
                2,
                4,
                17,
                32,
                613,
                80001
            }
        ):

            error = RuntimeError(
                "⚠️ [EXTRACT] Failed to extract Facebook Page insights for page_id "
                f"{page_id} from "
                f"{start_date} to "
                f"{end_date} due to API error "
                f"{e} then this request is eligible to retry."
            )

            error.retryable = True

            raise error from e

        # Non-retryable API error
        error = RuntimeError(
            "❌ [EXTRACT] Failed to extract Facebook Page insights for page_id "
            f"{page_id} from "
            f"{start_date} to "
            f"{end_date} due to API error "
            f"{e} then this request is not eligible to retry."
        )

        error.retryable = False

        raise error from e

        # Unknown non-retryable error
    except Exception as e:

        error = RuntimeError(
            "❌ [EXTRACT] Failed to extract Facebook Page insights for page_id "
            f"{page_id} from "
            f"{start_date} to "
            f"{end_date} due to "
            f"{e}."
        )

        error.retryable = False

        raise error from e
