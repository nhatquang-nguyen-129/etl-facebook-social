import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import pandas as pd

from facebook_business.adobjects.page import Page

from etl._facebook_client import (
    init_facebook_api,
    classify_facebook_error,
)

PAGE_METADATA_FIELDS = [
    "id",
    "name",
    "username",
    "category",
    "link",
    "fan_count",
    "followers_count",
]

def extract_page_access_token(
    *,
    access_token: str,
    page_id: str,
) -> str:
    """
    Extract Facebook Page access token
    ---
    Principles:
        1. Initialize Graph API client with system user access token
        2. Make API call for Page(page_id) endpoint with access_token field
        3. Page access token is required for Page Insights & Post Insights endpoints
    ---
    Returns:
        1. str:
            Page access token (never printed)
    """

    context = f"Facebook Page access token for page_id {page_id}"

    api = init_facebook_api(access_token=access_token, context=context)

    try:

        print(
            f"🔍 [EXTRACT] Extracting {context}..."
        )

        response = Page(page_id, api=api).api_get(fields=["access_token"])

        page_access_token = response.get("access_token")

        if not page_access_token:

            error = RuntimeError(
                f"❌ [EXTRACT] Failed to extract {context} due to empty access_token then system user must be assigned to this Page."
            )

            error.retryable = False

            raise error

        print(
            f"✅ [EXTRACT] Successfully extracted {context}."
        )

        return page_access_token

    except RuntimeError:

        raise

    except Exception as e:

        raise classify_facebook_error(e, context) from e

def extract_page_metadata(
    *,
    access_token: str,
    page_id: str,
) -> pd.DataFrame:
    """
    Extract Facebook Page metadata
    ---
    Principles:
        1. Initialize Graph API client with page access token
        2. Make API call for Page(page_id) endpoint
        3. Enforce dict to single-row DataFrame
    ---
    Returns:
        1. pandas.DataFrame:
            Single-row Facebook Page metadata record
    """

    context = f"Facebook Page metadata for page_id {page_id}"

    api = init_facebook_api(access_token=access_token, context=context)

    try:

        print(
            f"🔍 [EXTRACT] Extracting {context}..."
        )

        response = Page(page_id, api=api).api_get(fields=PAGE_METADATA_FIELDS)

        df = pd.DataFrame([dict(response)])

        print(
            f"✅ [EXTRACT] Successfully extracted {context}."
        )

        return df

    except Exception as e:

        raise classify_facebook_error(e, context) from e
