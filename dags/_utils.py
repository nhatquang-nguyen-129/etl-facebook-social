import os
import sys
from pathlib import Path
ROOT_FOLDER_LOCATION = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_FOLDER_LOCATION))

from datetime import (
    datetime,
    timedelta
)
from typing import Callable, TypeVar
import time

T = TypeVar("T")

def raw_direction(entity: str) -> str:
    """
    Resolve Google BigQuery raw table direction for current page
    ---
    Format:
        {PROJECT}.{COMPANY}_dataset_facebook_social_raw.{COMPANY}_table_facebook_social_{DEPARTMENT}_{ACCOUNT}_{entity}
    """

    project = os.getenv("PROJECT")

    company = os.getenv("COMPANY")

    department = os.getenv("DEPARTMENT")

    account = os.getenv("ACCOUNT")

    return (
        f"{project}."
        f"{company}_dataset_facebook_social_raw."
        f"{company}_table_facebook_social_{department}_{account}_{entity}"
    )

def enrich_context(df):
    """
    Enrich department and account columns explicitly
    (downstream dbt models must never parse them from table names)
    """

    df = df.copy()

    df.insert(0, "account", os.getenv("ACCOUNT"))

    df.insert(0, "department", os.getenv("DEPARTMENT"))

    return df

def split_date_range(
    start_date: str,
    end_date: str,
    chunk_days: int,
) -> list[tuple[str, str]]:
    """
    Split [start_date, end_date] into consecutive windows of at most chunk_days days
    """

    start = datetime.strptime(start_date, "%Y-%m-%d").date()

    end = datetime.strptime(end_date, "%Y-%m-%d").date()

    windows = []

    while start <= end:

        window_end = min(start + timedelta(days=chunk_days - 1), end)

        windows.append((start.strftime("%Y-%m-%d"), window_end.strftime("%Y-%m-%d")))

        start = window_end + timedelta(days=1)

    return windows

def shift_date(value: str, days: int) -> str:

    return (
        datetime.strptime(value, "%Y-%m-%d").date() + timedelta(days=days)
    ).strftime("%Y-%m-%d")

def run_with_retry(
    fn: Callable[[], T],
    *,
    label: str,
    attempts: int = 3,
    base_wait: int = 60,
    step_wait: int = 30,
) -> T:
    """
    Execute fn with orchestration-level retry
    ---
    Principles:
        1. Retry only errors flagged with `retryable = True`
        2. Linear backoff: base_wait + (attempt - 1) * step_wait seconds
        3. Raise RuntimeError when attempts are exhausted or error is non-retryable
    """

    for attempt in range(1, attempts + 1):

        try:

            return fn()

        except Exception as e:

            retryable = getattr(e, "retryable", False)

            print(
                f"⚠️ [DAGS] Failed to execute {label} with "
                f"{attempt}/{attempts} attempt(s) due to "
                f"{e}."
            )

            if not retryable:

                raise RuntimeError(
                    f"❌ [DAGS] Failed to execute {label} due to non-retryable error then DAG execution will be suspended."
                ) from e

            if attempt == attempts:

                raise RuntimeError(
                    f"❌ [DAGS] Failed to execute {label} due to exceeded attempt limit then DAG execution will be suspended."
                ) from e

            wait_to_retry = base_wait + (attempt - 1) * step_wait

            print(
                f"🔄 [DAGS] Waiting {wait_to_retry} second(s) before retrying {label}..."
            )

            time.sleep(wait_to_retry)

    raise RuntimeError(f"❌ [DAGS] Unreachable retry state for {label}.")
