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
)

POST_METADATA_FIELDS = [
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

def extract_post_metadata(
    *,
    access_token: str,
    page_id: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """
    Extract Facebook Page post metadata
    ---
    Principles:
        1. Initialize Graph API client with page access token
        2. Make API call for Page(page_id).get_posts filtered by created time window
        3. Iterate SDK cursor to handle pagination
        4. Flatten reactions / comments / shares total counts
        5. Enforce List[dict] to DataFrame
    ---
    Returns:
        1. pandas.DataFrame:
            Flattened Facebook Page post metadata records
    """

    context = (
        f"Facebook Page post metadata for page_id {page_id} from "
        f"{start_date} to {end_date}"
    )

    api = init_facebook_api(access_token=access_token, context=context)

    until = (
        datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
    ).strftime("%Y-%m-%d")

    try:

        print(
            f"🔍 [EXTRACT] Extracting {context}..."
        )

        cursor = Page(page_id, api=api).get_posts(
            fields=POST_METADATA_FIELDS,
            params={
                "since": start_date,
                "until": until,
                "limit": 100,
            },
        )

        rows = []

        for post in cursor:

            post = dict(post)

            rows.append({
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

        if not df.empty:

            df.insert(0, "page_id", str(page_id))

        print(
            f"✅ [EXTRACT] Successfully extracted {context} with "
            f"{len(df)} post(s)."
        )

        return df

    except Exception as e:

        raise classify_facebook_error(e, context) from e
