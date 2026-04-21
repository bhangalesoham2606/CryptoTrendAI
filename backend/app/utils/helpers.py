"""
CryptoTrend AI – Utility Helpers
----------------------------------
Reusable utility functions shared across services and routes.

Covers:
  - List chunking and safe indexing
  - Rounding / formatting helpers
  - Timestamp conversion utilities
  - Data validation helpers
  - Signal series filtering
"""

import math
import logging
from datetime import datetime, timezone
from typing import Optional, Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. Safe List Access
# ---------------------------------------------------------------------------

def safe_get(lst: list, index: int, default: Any = None) -> Any:
    """
    Returns lst[index] without raising IndexError.
    Returns `default` if the index is out of range.

    Args:
        lst:     Any list
        index:   Target index (supports negative indexing)
        default: Value returned on out-of-bounds access

    Returns:
        lst[index] or default
    """
    try:
        return lst[index]
    except IndexError:
        return default


# ---------------------------------------------------------------------------
# 2. Round to N Decimal Places (handles None safely)
# ---------------------------------------------------------------------------

def safe_round(value: Optional[float], decimals: int = 4) -> Optional[float]:
    """
    Rounds a float to `decimals` places.
    Returns None if value is None or NaN.

    Args:
        value:    Float value to round (can be None)
        decimals: Number of decimal places (default: 4)

    Returns:
        Rounded float or None
    """
    if value is None:
        return None
    if math.isnan(value) or math.isinf(value):
        return None
    return round(value, decimals)


# ---------------------------------------------------------------------------
# 3. Timestamp Utilities
# ---------------------------------------------------------------------------

def ms_to_iso(ms_timestamp: int) -> str:
    """
    Converts a millisecond Unix timestamp to an ISO 8601 UTC string.

    Args:
        ms_timestamp: Timestamp in milliseconds (e.g. CoinGecko format)

    Returns:
        ISO string, e.g. '2024-01-15T12:00:00'
    """
    dt = datetime.utcfromtimestamp(ms_timestamp / 1000)
    return dt.isoformat()


def iso_to_ms(iso_string: str) -> int:
    """
    Converts an ISO 8601 UTC string back to millisecond Unix timestamp.

    Args:
        iso_string: ISO 8601 string, e.g. '2024-01-15T12:00:00'

    Returns:
        Unix timestamp in milliseconds
    """
    dt = datetime.fromisoformat(iso_string)
    return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1000)


def utc_now_iso() -> str:
    """Returns the current UTC time as an ISO 8601 string."""
    return datetime.utcnow().isoformat()


# ---------------------------------------------------------------------------
# 4. List Chunking
# ---------------------------------------------------------------------------

def chunk_list(lst: list, size: int) -> list[list]:
    """
    Splits a list into chunks of a given size.
    The last chunk may be smaller than `size`.

    Args:
        lst:  Input list
        size: Maximum chunk size (must be > 0)

    Returns:
        List of sub-lists

    Example:
        chunk_list([1,2,3,4,5], 2) → [[1,2], [3,4], [5]]
    """
    if size <= 0:
        raise ValueError("Chunk size must be a positive integer.")
    return [lst[i : i + size] for i in range(0, len(lst), size)]


# ---------------------------------------------------------------------------
# 5. Remove None-padded warm-up entries from a series
# ---------------------------------------------------------------------------

def trim_warmup(series: list[dict], key: str = "rsi") -> list[dict]:
    """
    Removes leading entries where a specified indicator key is still None
    (i.e. still in the warm-up period).

    Useful for frontend charts that should only show meaningful data.

    Args:
        series: List of dicts (e.g. from /indicators endpoint)
        key:    Indicator key to check for None (default: 'rsi')

    Returns:
        Trimmed list starting from the first non-None entry for `key`
    """
    for i, point in enumerate(series):
        if point.get(key) is not None:
            logger.debug(f"Trimmed {i} warm-up entries (key='{key}')")
            return series[i:]
    return []  # All values were None


# ---------------------------------------------------------------------------
# 6. Filter Signal Series by Signal Type
# ---------------------------------------------------------------------------

def filter_signals(
    signal_series: list[dict],
    signal_type: str,  # 'BUY' | 'SELL' | 'HOLD'
) -> list[dict]:
    """
    Filters a signal series to return only entries matching a given type.

    Args:
        signal_series: Output from signal_generator.generate_signals()
        signal_type:   'BUY', 'SELL', or 'HOLD'

    Returns:
        Filtered list of signal dicts
    """
    allowed = {"BUY", "SELL", "HOLD"}
    signal_type = signal_type.upper()

    if signal_type not in allowed:
        raise ValueError(f"Invalid signal_type '{signal_type}'. Must be one of {allowed}")

    return [s for s in signal_series if s.get("signal") == signal_type]


# ---------------------------------------------------------------------------
# 7. Summarise a Signal Series
# ---------------------------------------------------------------------------

def summarise_signals(signal_series: list[dict]) -> dict:
    """
    Computes a statistical summary of a signal series.

    Args:
        signal_series: List of signal dicts from generate_signals()

    Returns:
        Dict with total counts, percentages, and average confidence per signal
    """
    totals = {"BUY": 0, "SELL": 0, "HOLD": 0}
    confidence_sum = {"BUY": 0.0, "SELL": 0.0, "HOLD": 0.0}

    for s in signal_series:
        sig = s.get("signal", "HOLD")
        conf = s.get("confidence", 0)
        if sig in totals:
            totals[sig] += 1
            confidence_sum[sig] += conf

    total = len(signal_series)

    summary = {
        "total": total,
        "counts": totals,
        "percentages": {
            k: round((v / total * 100), 2) if total > 0 else 0.0
            for k, v in totals.items()
        },
        "avg_confidence": {
            k: round(confidence_sum[k] / totals[k], 2) if totals[k] > 0 else 0.0
            for k in totals
        },
    }

    return summary


# ---------------------------------------------------------------------------
# 8. Validate Coin ID Format
# ---------------------------------------------------------------------------

def validate_coin_id(coin_id: str) -> str:
    """
    Normalises and validates a CoinGecko coin ID string.
    CoinGecko IDs are lowercase, hyphenated (e.g. 'bitcoin', 'usd-coin').

    Args:
        coin_id: Raw coin ID string from the request

    Returns:
        Normalised (lowercase, stripped) coin ID

    Raises:
        ValueError: If the coin_id contains invalid characters
    """
    normalised = coin_id.strip().lower()

    # Allow letters, digits, and hyphens only (CoinGecko ID format)
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789-")
    invalid = set(normalised) - allowed

    if invalid:
        raise ValueError(
            f"Invalid coin_id '{coin_id}'. "
            f"Contains disallowed characters: {invalid}"
        )

    if len(normalised) < 1 or len(normalised) > 60:
        raise ValueError(
            f"coin_id must be between 1 and 60 characters, got {len(normalised)}."
        )

    return normalised
