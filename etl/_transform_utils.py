import json
import math

def normalize_insight_value(value) -> tuple[float, str | None]:
    """
    Normalize Graph API insights value
    ---
    Principles:
        1. Numeric value is returned as float without breakdown
        2. Dict value (e.g. reactions by type) is summed and kept as JSON breakdown
        3. Missing / invalid value is returned as 0.0
    ---
    Returns:
        1. tuple[float, str | None]:
            (value, value_breakdown)
    """

    if isinstance(value, bool):

        return float(value), None

    if isinstance(value, (int, float)):

        return (0.0 if math.isnan(value) else float(value)), None

    if isinstance(value, dict):

        total = sum(
            float(v) for v in value.values()
            if isinstance(v, (int, float)) and not isinstance(v, bool)
        )

        return total, json.dumps(value, ensure_ascii=False, sort_keys=True)

    if isinstance(value, str):

        try:

            return float(value), None

        except ValueError:

            return 0.0, None

    return 0.0, None
