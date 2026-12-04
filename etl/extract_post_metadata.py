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

def extract_post_metadata(
    access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """
    Extract Facebook Page post metadata
    ---
    Principles:
        1. Initialize Facebook Graph API client with Page access token
        2. Make API call for Page(page_id).get_posts endpoint filtered by created time window
        3. Iterate SDK cursor to handle pagination
        4. Flatten reactions, comments and shares total counts
        5. Enforce List[dict] to DataFrame
    ---
    Returns:
        1. pandas.DataFrame:
            Flattened Facebook Page post metadata records
    """

    # Initialize Facebook Graph API client
    try:

        print(
            "🔍 [EXTRACT] Initializing Facebook Graph API client for page_id "
            f"{page_id}..."
        )

        post_metadata_session = FacebookSession(
            access_token=access_token,
            timeout=180,
        )

        post_metadata_api = FacebookAdsApi(
            post_metadata_session,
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

    # Make Facebook Graph API call for Page posts
    fields = [
        "id",
        "created_time",
        "updated_time",
        "message",
        "permalink_url",
        "full_picture",
        "status_type",
        "is_published",
        "shares",
        "reactions.limit(0).summary(true)",
        "comments.limit(0).summary(true)",
    ]

    params = {
        "since": start_date,
        "until": (
            datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
        ).strftime("%Y-%m-%d"),
        "limit": 100,
    }

    try:

        print(
            "🔍 [EXTRACT] Extracting Facebook Page post metadata for page_id "
            f"{page_id} from "
            f"{start_date} to "
            f"{end_date}..."
        )

        posts = Page(
            page_id,
            api=post_metadata_api,
        ).get_posts(
            fields=fields,
            params=params,
        )

        rows = []

        for post in posts:

            post = dict(post)

            rows.append({
                "page_id": str(page_id),
                "post_id": post.get("id"),
                "created_time": post.get("created_time"),
                "updated_time": post.get("updated_time"),
                "message": post.get("message"),
                "permalink_url": post.get("permalink_url"),
                "full_picture": post.get("full_picture"),
                "status_type": post.get("status_type"),
                "is_published": post.get("is_published"),
                "shares_total": (post.get("shares") or {}).get("count", 0),
                "reactions_total": ((post.get("reactions") or {}).get("summary") or {}).get("total_count", 0),
                "comments_total": ((post.get("comments") or {}).get("summary") or {}).get("total_count", 0),
            })

        df = pd.DataFrame(rows)

        print(
            "✅ [EXTRACT] Successfully extracted Facebook Page post metadata with "
            f"{len(df)} post(s) for page_id "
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
                "❌ [EXTRACT] Failed to extract Facebook Page post metadata for page_id "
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
                "⚠️ [EXTRACT] Failed to extract Facebook Page post metadata for page_id "
                f"{page_id} from "
                f"{start_date} to "
                f"{end_date} due to API error "
                f"{e} then this request is eligible to retry."
            )

            error.retryable = True

            raise error from e

        # Non-retryable API error
        error = RuntimeError(
            "❌ [EXTRACT] Failed to extract Facebook Page post metadata for page_id "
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
            "❌ [EXTRACT] Failed to extract Facebook Page post metadata for page_id "
            f"{page_id} from "
            f"{start_date} to "
            f"{end_date} due to "
            f"{e}."
        )

        error.retryable = False

        raise error from e
