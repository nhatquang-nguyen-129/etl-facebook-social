import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd

from facebook_business.api import FacebookAdsApi
from facebook_business.session import FacebookSession
from facebook_business.adobjects.page import Page
from facebook_business.exceptions import FacebookRequestError

def extract_page_metadata(
    access_token: str,
    page_id: str,
) -> pd.DataFrame:
    """
    Extract Facebook Page metadata
    ---
    Principles:
        1. Initialize Facebook Graph API client with Page access token
        2. Make API call for Page(page_id) endpoint
        3. Append extracted JSON data to list[dict]
        4. Enforce List[dict] to single-row DataFrame
    ---
    Returns:
        1. pandas.DataFrame:
            Single-row Facebook Page metadata record
    """

    # Initialize Facebook Graph API client
    try:

        print(
            "🔍 [EXTRACT] Initializing Facebook Graph API client for page_id "
            f"{page_id}..."
        )

        page_metadata_session = FacebookSession(
            access_token=access_token,
            timeout=180,
        )

        page_metadata_api = FacebookAdsApi(
            page_metadata_session,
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

    # Make Facebook Graph API call for Page metadata
    fields = [
        "id",
        "name",
        "username",
        "category",
        "link",
        "fan_count",
        "followers_count",
    ]

    try:

        print(
            "🔍 [EXTRACT] Extracting Facebook Page metadata for page_id "
            f"{page_id}..."
        )

        response = Page(
            page_id,
            api=page_metadata_api,
        ).api_get(fields=fields)

        df = pd.DataFrame([dict(response)])

        print(
            "✅ [EXTRACT] Successfully extracted Facebook Page metadata for page_id "
            f"{page_id}."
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
                "❌ [EXTRACT] Failed to extract Facebook Page metadata for page_id "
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
                "⚠️ [EXTRACT] Failed to extract Facebook Page metadata for page_id "
                f"{page_id} due to API error "
                f"{e} then this request is eligible to retry."
            )

            error.retryable = True

            raise error from e

        # Non-retryable API error
        error = RuntimeError(
            "❌ [EXTRACT] Failed to extract Facebook Page metadata for page_id "
            f"{page_id} due to API error "
            f"{e} then this request is not eligible to retry."
        )

        error.retryable = False

        raise error from e

        # Unknown non-retryable error
    except Exception as e:

        error = RuntimeError(
            "❌ [EXTRACT] Failed to extract Facebook Page metadata for page_id "
            f"{page_id} due to "
            f"{e}."
        )

        error.retryable = False

        raise error from e
