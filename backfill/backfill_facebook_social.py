import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

import argparse
from datetime import datetime
import traceback

from google.cloud import secretmanager
from google.api_core.client_options import ClientOptions

from dags.dags_facebook_social import dags_facebook_social

COMPANY = os.getenv("COMPANY")
PROJECT = os.getenv("PROJECT")
DEPARTMENT = os.getenv("DEPARTMENT")
ACCOUNT = os.getenv("ACCOUNT")

def backfill():
    """
    Backfill Facebook Social
    ---
    Principles:
        1. Resolve execution time window from CLI argument --start_date and --end_date
        2. Validate OS environment variables
        3. Load page_id and system user access token from GCP Secret Manager
        4. Dispatch execution to DAG orchestrator
    ---
    Returns:
        None
    """

    parser = argparse.ArgumentParser(
        description="Manual Facebook Social ETL executor"
    )

    parser.add_argument(
        "--start_date",
        required=True,
        help="Start date in YYYY-MM-DD format"
    )

    parser.add_argument(
        "--end_date",
        required=True,
        help="End date in YYYY-MM-DD format"
    )

    args = parser.parse_args()

    if not all([
        COMPANY,
        PROJECT,
        DEPARTMENT,
        ACCOUNT,
    ]):

        raise EnvironmentError(
            "❌ [BACKFILL] Failed to execute Facebook Social backfill due to missing required environment variables."
        )

    try:

        start_date = datetime.strptime(args.start_date, "%Y-%m-%d").strftime("%Y-%m-%d")

        end_date = datetime.strptime(args.end_date, "%Y-%m-%d").strftime("%Y-%m-%d")

    except ValueError:

        raise ValueError(
            "❌ [BACKFILL] Failed to execute Facebook Social backfill due to start_date and end_date must be in YYYY-MM-DD format."
        )

    if start_date > end_date:

        raise ValueError(
            "❌ [BACKFILL] Failed to execute Facebook Social backfill due to start_date must be less than or equal to end_date."
        )

    print(
        "🔄 [BACKFILL] Triggering to execute Facebook Social backfill for "
        f"{ACCOUNT} page of "
        f"{DEPARTMENT} department in "
        f"{COMPANY} company from "
        f"{start_date} to "
        f"{end_date} on Google Cloud Project "
        f"{PROJECT}..."
    )

    # Initialize Google Secret Manager
    try:

        print(
            "🔍 [BACKFILL] Initialize Google Secret Manager client..."
        )

        google_secret_client = secretmanager.SecretManagerServiceClient(
            client_options=ClientOptions(
                api_endpoint="secretmanager.googleapis.com"
            )
        )

        print(
            "✅ [BACKFILL] Successfully initialized Google Secret Manager client."
        )

    except Exception as e:

        raise RuntimeError(
            "❌ [BACKFILL] Failed to initialize Google Secret Manager client due to "
            f"{e}."
        )

    # Resolve page_id from Google Secret Manager
    secret_page_id = (
        f"{COMPANY}_secret_{DEPARTMENT}_facebook_page_id_{ACCOUNT}"
    )

    secret_page_name = (
        f"projects/{PROJECT}/secrets/{secret_page_id}/versions/latest"
    )

    try:

        print(
            "🔍 [BACKFILL] Retrieving Facebook Page secret_page_id "
            f"{secret_page_name} from Google Secret Manager..."
        )

        secret_page_response = google_secret_client.access_secret_version(
            name=secret_page_name,
            timeout=10.0,
        )

        page_id = secret_page_response.payload.data.decode("utf-8").strip()

        print(
            "✅ [BACKFILL] Successfully retrieved Facebook Page page_id "
            f"{page_id} from Google Secret Manager."
        )

    except Exception as e:

        raise RuntimeError(
            "❌ [BACKFILL] Failed to retrieve Facebook Page page_id from Google Secret Manager due to "
            f"{e}."
        )

    # Resolve system user access_token from Google Secret Manager
    secret_token_id = (
        f"{COMPANY}_secret_all_facebook_token_access_system"
    )

    secret_token_name = (
        f"projects/{PROJECT}/secrets/{secret_token_id}/versions/latest"
    )

    try:

        print(
            "🔍 [BACKFILL] Retrieving Facebook system user access token with secret_token_name "
            f"{secret_token_name} from Google Secret Manager..."
        )

        secret_token_response = google_secret_client.access_secret_version(
            name=secret_token_name,
            timeout=10.0,
        )

        access_token = secret_token_response.payload.data.decode("utf-8").strip()

        print(
            "✅ [BACKFILL] Successfully retrieved Facebook system user access token from Google Secret Manager."
        )

    except Exception as e:

        raise RuntimeError(
            "❌ [BACKFILL] Failed to retrieve Facebook system user access token from Google Secret Manager due to "
            f"{e}."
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

        backfill()

    except Exception:

        print(
            "❌ [BACKFILL] Failed to execute Facebook Social backfill due to..."
        )

        traceback.print_exc()

        sys.exit(1)
