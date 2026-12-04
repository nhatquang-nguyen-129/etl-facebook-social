import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd
import time

from facebook_business.api import FacebookAdsApi
from facebook_business.session import FacebookSession
from facebook_business.adobjects.pagepost import PagePost
from facebook_business.exceptions import FacebookRequestError

def extract_post_insights(
    access_token: str,
    page_id: str,
    post_ids: list[str],
) -> pd.DataFrame:
    """
    Extract Facebook Page post insights (lifetime)
    ---
    Principles:
        1. Initialize Facebook Graph API client with Page access token
        2. Make API call for PagePost(post_id).get_insights endpoint for each post_id
        3. Skip deprecated metrics (error 100) for remaining posts
        4. Collect failed post_id(s) with retryable flag for DAG-level retry
        5. Enforce List[dict] to long-format DataFrame
    ---
    Returns:
        1. pandas.DataFrame:
            Long-format Facebook Page post insights records (page_id, post_id, metric, value)
            with `failed_post_ids` and `retryable` in DataFrame.attrs
    """

    # Validate input
    if not post_ids:

        print(
            "⚠️ [EXTRACT] Failed to extract Facebook Page post insights for page_id "
            f"{page_id} due to no input post_ids then extraction will be suspended."
        )

        df = pd.DataFrame(columns=["page_id", "post_id", "metric", "value"])

        df.attrs["failed_post_ids"] = []

        df.attrs["retryable"] = False

        return df

    # Initialize Facebook Graph API client
    try:

        print(
            "🔍 [EXTRACT] Initializing Facebook Graph API client for page_id "
            f"{page_id}..."
        )

        post_insights_session = FacebookSession(
            access_token=access_token,
            timeout=180,
        )

        post_insights_api = FacebookAdsApi(
            post_insights_session,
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

    # Make Facebook Graph API call for post insights
    # Meta deprecates Post Insights metrics regularly then verify against the Graph API version in use
    # Keep in sync with vars.post_metrics in dbt/dbt_project.yml
    metrics = [
        "post_impressions_unique",
        "post_impressions",
        "post_clicks",
        "post_reactions_by_type_total",
        "post_video_views",
    ]

    print(
        "🔍 [EXTRACT] Extracting Facebook Page post insights for page_id "
        f"{page_id} with "
        f"{len(post_ids)} post_id(s) and "
        f"{len(metrics)} metric(s)..."
    )

    rows = []

    failed_post_ids = []

    retryable = True

    for post_id in post_ids:

        post = PagePost(
            post_id,
            api=post_insights_api,
        )

        try:

            try:

                insights = list(
                    post.get_insights(
                        params={
                            "metric": ",".join(metrics),
                            "period": "lifetime",
                        }
                    )
                )

            except FacebookRequestError as e:

                if e.api_error_code() != 100:

                    raise

                insights = []

                for metric in list(metrics):

                    try:

                        insights.extend(
                            post.get_insights(
                                params={
                                    "metric": metric,
                                    "period": "lifetime",
                                }
                            )
                        )

                    except FacebookRequestError as metric_error:

                        if metric_error.api_error_code() != 100:

                            raise

                        metrics.remove(metric)

                        print(
                            "⚠️ [EXTRACT] Skipped deprecated or unsupported Facebook Page post insights metric "
                            f"{metric} for remaining post(s)."
                        )

            for insight in insights:

                insight = dict(insight)

                values = insight.get("values") or [{}]

                rows.append({
                    "page_id": str(page_id),
                    "post_id": post_id,
                    "metric": insight.get("name"),
                    "value": values[0].get("value"),
                })

        except FacebookRequestError as e:

            api_error_code = None

            http_status = None

            try:

                api_error_code = e.api_error_code()

                http_status = e.http_status()

            except Exception:

                pass

            failed_post_ids.append(post_id)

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

                print(
                    "⚠️ [EXTRACT] Failed to extract Facebook Page post insights for post_id "
                    f"{post_id} due to API error "
                    f"{e} then this request is eligible to retry."
                )

            # Expired token or non-retryable API error
            else:

                retryable = False

                print(
                    "❌ [EXTRACT] Failed to extract Facebook Page post insights for post_id "
                    f"{post_id} due to API error "
                    f"{e} then this request is not eligible to retry."
                )

            # Unknown non-retryable error
        except Exception as e:

            failed_post_ids.append(post_id)

            retryable = False

            print(
                "❌ [EXTRACT] Failed to extract Facebook Page post insights for post_id "
                f"{post_id} due to "
                f"{e}."
            )

        time.sleep(0.2)

    df = pd.DataFrame(
        rows,
        columns=[
            "page_id",
            "post_id",
            "metric",
            "value",
        ],
    )

    df.attrs["failed_post_ids"] = failed_post_ids

    df.attrs["retryable"] = retryable if failed_post_ids else False

    print(
        "✅ [EXTRACT] Successfully extracted Facebook Page post insights with "
        f"{len(post_ids) - len(failed_post_ids)}/{len(post_ids)} post(s) and "
        f"{len(df)} row(s) for page_id "
        f"{page_id}."
    )

    return df
