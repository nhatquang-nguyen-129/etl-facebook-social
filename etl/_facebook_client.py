import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from facebook_business.api import FacebookAdsApi
from facebook_business.session import FacebookSession
from facebook_business.exceptions import FacebookRequestError

# Pin Graph API version via env (e.g. "v24.0"); fallback to facebook-business SDK default
API_VERSION = os.getenv("API_VERSION") or None

# Graph API error codes
_ERROR_CODE_TOKEN_INVALID = 190
_ERROR_CODES_RETRYABLE = {1, 2, 4, 17, 32, 341, 613, 80001}
_ERROR_CODE_INVALID_PARAMETER = 100

def init_facebook_api(
    *,
    access_token: str,
    context: str,
) -> FacebookAdsApi:
    """
    Initialize Facebook Graph API client
    ---
    Principles:
        1. Initialize FacebookSession with access_token
        2. Initialize FacebookAdsApi with optional pinned API_VERSION
        3. Flag initialization failure as non-retryable
    ---
    Returns:
        1. FacebookAdsApi
    """

    try:

        session = FacebookSession(
            access_token=access_token,
            timeout=180,
        )

        return FacebookAdsApi(
            session,
            api_version=API_VERSION,
        )

    except Exception as e:

        error = RuntimeError(
            f"❌ [EXTRACT] Failed to initialize Facebook Graph API client for {context} due to "
            f"{e}."
        )

        error.retryable = False

        raise error from e

def is_invalid_metric_error(e: Exception) -> bool:
    """
    Detect Graph API error raised by deprecated / unsupported insights metric
    """

    if not isinstance(e, FacebookRequestError):

        return False

    try:

        return e.api_error_code() == _ERROR_CODE_INVALID_PARAMETER

    except Exception:

        return False

def classify_facebook_error(
    e: Exception,
    context: str,
) -> RuntimeError:
    """
    Classify Facebook Graph API error into retryable / non-retryable RuntimeError
    ---
    Principles:
        1. Expired or invalid token (190) is non-retryable then re-authentication is required
        2. HTTP 5xx and throttling codes are retryable
        3. Everything else is non-retryable
    ---
    Returns:
        1. RuntimeError:
            Error with `retryable` attribute for orchestration-level retry logic
    """

    if isinstance(e, FacebookRequestError):

        api_error_code = None

        http_status = None

        try:

            api_error_code = e.api_error_code()

            http_status = e.http_status()

        except Exception:

            pass

        if api_error_code == _ERROR_CODE_TOKEN_INVALID:

            error = RuntimeError(
                f"❌ [EXTRACT] Failed to extract {context} due to expired or invalid access token then manual re-authentication is required."
            )

            error.retryable = False

            return error

        if (
            (http_status and http_status >= 500)
            or api_error_code in _ERROR_CODES_RETRYABLE
        ):

            error = RuntimeError(
                f"⚠️ [EXTRACT] Failed to extract {context} due to API error "
                f"{e} then this request is eligible to retry."
            )

            error.retryable = True

            return error

        error = RuntimeError(
            f"❌ [EXTRACT] Failed to extract {context} due to API error "
            f"{e} then this request is not eligible to retry."
        )

        error.retryable = False

        return error

    error = RuntimeError(
        f"❌ [EXTRACT] Failed to extract {context} due to "
        f"{e}."
    )

    error.retryable = False

    return error
