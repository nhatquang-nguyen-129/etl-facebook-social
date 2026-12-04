import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[0]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import (
    datetime,
    timedelta
)
from zoneinfo import ZoneInfo
import traceback

from auth.google_secret_manager import get_secret
from dags.dags_facebook_social import dags_facebook_social

COMPANY = os.getenv("COMPANY")
PROJECT = os.getenv("PROJECT")
DEPARTMENT = os.getenv("DEPARTMENT")
ACCOUNT = os.getenv("ACCOUNT")
MODE = os.getenv("MODE")

ICT = ZoneInfo("Asia/Ho_Chi_Minh")

def resolve_date_range(
    mode: str,
    today: datetime | None = None,
) -> tuple[str, str]:
    """
    Resolve execution time window from MODE
    ---
    Returns:
        1. tuple[str, str]:
            (start_date, end_date) in YYYY-MM-DD format
    """

    today = today or datetime.now(ICT)

    if mode == "today":

        start_date = end_date = today

    elif mode == "last3days":

        start_date = today - timedelta(days=3)

        end_date = today - timedelta(days=1)

    elif mode == "last7days":

        start_date = today - timedelta(days=7)

        end_date = today - timedelta(days=1)

    elif mode == "last28days":

        start_date = today - timedelta(days=28)

        end_date = today - timedelta(days=1)

    elif mode == "thismonth":

        start_date = today.replace(day=1)

        end_date = today

    elif mode == "lastmonth":

        end_date = today.replace(day=1) - timedelta(days=1)

        start_date = end_date.replace(day=1)

    else:

        raise ValueError(
            "⚠️ [MAIN] Failed to resolve date range due to unsupported mode "
            f"{mode}."
        )

    return start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")

def main():
    """
    Main Facebook Social entrypoint
    ---
    Principles:
        1. Read & validate OS environment variables
        2. Resolve execution time window from MODE
        3. Load page_id and system user access token from GCP Secret Manager
        4. Dispatch execution to DAG orchestrator
    ---
    Returns:
        None
    """

    if not all([
        COMPANY,
        PROJECT,
        DEPARTMENT,
        ACCOUNT,
        MODE
    ]):

        raise EnvironmentError(
            "❌ [MAIN] Failed to execute Facebook Social main entrypoint due to missing required environment variables."
        )

    print(
        "🔄 [MAIN] Triggering to execute Facebook Social main entrypoint from "
        f"{ACCOUNT} page of "
        f"{DEPARTMENT} department in "
        f"{COMPANY} company with "
        f"{MODE} mode to Google Cloud project "
        f"{PROJECT}..."
    )

    # Resolve input time range
    start_date, end_date = resolve_date_range(MODE)

    print(
        "✅ [MAIN] Successfully resolved "
        f"{MODE} mode to date range from "
        f"{start_date} to "
        f"{end_date}."
    )

    # Resolve page_id and system user access token
    page_id = get_secret(
        project=PROJECT,
        secret_id=f"{COMPANY}_secret_{DEPARTMENT}_facebook_page_id_{ACCOUNT}",
        sensitive=False,
    )

    access_token = get_secret(
        project=PROJECT,
        secret_id=f"{COMPANY}_secret_all_facebook_token_access_system",
    )

    # Execute DAGS
    dags_facebook_social(
        access_token=access_token,
        page_id=page_id,
        start_date=start_date,
        end_date=end_date,
    )

    # Entrypoint
if __name__ == "__main__":

    try:

        main()

    except Exception:

        print(
            "❌ [MAIN] Failed to execute Facebook Social main entrypoint due to..."
        )

        traceback.print_exc()

        sys.exit(1)
