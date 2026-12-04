import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from google.cloud import secretmanager
from google.api_core.client_options import ClientOptions

_google_secret_client: secretmanager.SecretManagerServiceClient | None = None

def _init_google_secret_client() -> secretmanager.SecretManagerServiceClient:
    """
    Initialize Google Secret Manager client (singleton)
    ---
    Returns:
        1. secretmanager.SecretManagerServiceClient
    """

    global _google_secret_client

    if _google_secret_client is not None:

        return _google_secret_client

    try:

        print(
            "🔍 [AUTH] Initializing Google Secret Manager client..."
        )

        _google_secret_client = secretmanager.SecretManagerServiceClient(
            client_options=ClientOptions(
                api_endpoint="secretmanager.googleapis.com"
            )
        )

        print(
            "✅ [AUTH] Successfully initialized Google Secret Manager client."
        )

        return _google_secret_client

    except Exception as e:

        raise RuntimeError(
            "❌ [AUTH] Failed to initialize Google Secret Manager client due to "
            f"{e}."
        ) from e

def get_secret(
    *,
    project: str,
    secret_id: str,
    sensitive: bool = True,
) -> str:
    """
    Get secret value from Google Secret Manager
    ---
    Principles:
        1. Initialize Google Secret Manager client
        2. Resolve full secret version name with latest version
        3. Access secret version and decode payload
        4. Never print sensitive secret values
    ---
    Returns:
        1. str:
            Decoded secret value
    """

    client = _init_google_secret_client()

    secret_name = f"projects/{project}/secrets/{secret_id}/versions/latest"

    try:

        print(
            "🔍 [AUTH] Retrieving secret "
            f"{secret_name} from Google Secret Manager..."
        )

        response = client.access_secret_version(
            name=secret_name,
            timeout=10.0,
        )

        value = response.payload.data.decode("utf-8").strip()

        print(
            "✅ [AUTH] Successfully retrieved secret "
            f"{secret_id}"
            + ("." if sensitive else f" with value {value}.")
        )

        return value

    except Exception as e:

        raise RuntimeError(
            "❌ [AUTH] Failed to retrieve secret "
            f"{secret_name} from Google Secret Manager due to "
            f"{e}."
        ) from e
