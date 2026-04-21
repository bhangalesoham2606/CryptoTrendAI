"""
CryptoTrend AI – Data Fetcher Service
---------------------------------------
Responsible for fetching OHLCV (Open, High, Low, Close, Volume)
cryptocurrency market data from the CoinGecko public API.

CoinGecko Free Tier Docs:
https://www.coingecko.com/en/api/documentation

No API key required for basic endpoints (rate limit: ~30 req/min).

CACHING:
  All three fetch functions use an in-memory TTL cache to avoid
  hitting the CoinGecko rate limit (429) on repeated calls.
  Default TTL = 5 minutes. Change CACHE_TTL_SECONDS to adjust.
"""

import httpx
import time
from datetime import datetime
from typing import Optional, Any
import logging

# ---------------------------------------------------------------------------
# Logger Setup
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

COINGECKO_BASE_URL = "https://api.coingecko.com/api/v3"

REQUEST_TIMEOUT = 20  # seconds

# Cache TTL: how long before a cached response is considered stale
CACHE_TTL_SECONDS = 300  # 5 minutes

# Supported vs-currencies for price conversion
SUPPORTED_CURRENCIES = {"usd", "eur", "gbp", "inr", "btc"}

# Allowed OHLC day windows accepted by CoinGecko
VALID_OHLC_DAYS = {1, 7, 14, 30, 90, 180, 365}


# ---------------------------------------------------------------------------
# Simple In-Memory TTL Cache
# ---------------------------------------------------------------------------

class _TTLCache:
    """
    Lightweight in-process TTL cache.
    Stores {cache_key: (data, expires_at_timestamp)}.
    Thread-safe for single-process async usage.
    """

    def __init__(self):
        self._store: dict[str, tuple[Any, float]] = {}

    def get(self, key: str) -> Optional[Any]:
        """Return cached value if it exists and hasn't expired. Else None."""
        entry = self._store.get(key)
        if entry is None:
            return None
        data, expires_at = entry
        if time.monotonic() > expires_at:
            del self._store[key]   # Evict stale entry
            logger.debug(f"Cache MISS (expired) → {key}")
            return None
        logger.debug(f"Cache HIT → {key}")
        return data

    def set(self, key: str, data: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
        """Store a value with a TTL (in seconds)."""
        self._store[key] = (data, time.monotonic() + ttl)
        logger.debug(f"Cache SET → {key} (TTL={ttl}s)")

    def invalidate(self, key: str) -> None:
        """Remove a specific key from the cache."""
        self._store.pop(key, None)

    def clear(self) -> None:
        """Wipe the entire cache."""
        self._store.clear()


# Module-level cache instance (shared across all requests in the process)
_cache = _TTLCache()


# ---------------------------------------------------------------------------
# Helper – build a shared async HTTP client
# ---------------------------------------------------------------------------

def _get_client() -> httpx.AsyncClient:
    """Returns a configured async HTTP client with timeout and headers."""
    return httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT,
        headers={
            "Accept":     "application/json",
            "User-Agent": "CryptoTrendAI/1.0",
        },
    )


# ---------------------------------------------------------------------------
# 1. Fetch OHLC Price Data
# ---------------------------------------------------------------------------

async def fetch_ohlc(
    coin_id: str = "bitcoin",
    vs_currency: str = "usd",
    days: int = 30,
) -> list[dict]:
    """
    Fetch OHLC candlestick data for a given cryptocurrency.
    Results are cached for CACHE_TTL_SECONDS to avoid rate-limit (429) errors.

    Args:
        coin_id:     CoinGecko coin ID (e.g. 'bitcoin', 'ethereum')
        vs_currency: Quote currency (e.g. 'usd', 'inr')
        days:        Number of days of historical data (must be in VALID_OHLC_DAYS)

    Returns:
        List of OHLC dicts: [{ timestamp, open, high, low, close }, ...]
    """
    # --- Input validation ---
    if vs_currency.lower() not in SUPPORTED_CURRENCIES:
        raise ValueError(
            f"Unsupported currency '{vs_currency}'. "
            f"Choose from: {SUPPORTED_CURRENCIES}"
        )

    if days not in VALID_OHLC_DAYS:
        raise ValueError(
            f"Invalid days value '{days}'. "
            f"Must be one of: {sorted(VALID_OHLC_DAYS)}"
        )

    # --- Cache lookup ---
    cache_key = f"ohlc:{coin_id}:{vs_currency}:{days}"
    cached = _cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"{COINGECKO_BASE_URL}/coins/{coin_id}/ohlc"
    params = {
        "vs_currency": vs_currency.lower(),
        "days": days,
    }

    logger.info(f"[API] Fetching OHLC → coin={coin_id}, currency={vs_currency}, days={days}")

    async with _get_client() as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error(f"CoinGecko HTTP {e.response.status_code}: {e.response.text}")
            raise RuntimeError(
                f"CoinGecko API returned {e.response.status_code}: {e.response.text}"
            )
        except httpx.RequestError as e:
            logger.error(f"Network error: {e}")
            raise RuntimeError(f"Network error: {e}")

    # CoinGecko OHLC format: [[timestamp_ms, open, high, low, close], ...]
    raw: list[list] = response.json()

    ohlc_data = [
        {
            "timestamp": datetime.utcfromtimestamp(entry[0] / 1000).isoformat(),
            "open":  entry[1],
            "high":  entry[2],
            "low":   entry[3],
            "close": entry[4],
        }
        for entry in raw
    ]

    _cache.set(cache_key, ohlc_data)
    logger.info(f"Fetched {len(ohlc_data)} OHLC candles for '{coin_id}' → cached")
    return ohlc_data


# ---------------------------------------------------------------------------
# 2. Fetch Simple Price (current spot price)
# ---------------------------------------------------------------------------

async def fetch_current_price(
    coin_ids: list[str],
    vs_currency: str = "usd",
) -> dict:
    """
    Fetch current spot price for one or more coins.
    Uses a shorter 60-second cache TTL since price data changes frequently.

    Args:
        coin_ids:    List of CoinGecko coin IDs (e.g. ['bitcoin', 'ethereum'])
        vs_currency: Quote currency (e.g. 'usd')

    Returns:
        Dict: { 'bitcoin': { 'usd': 43000.5, 'usd_24h_change': 1.2 }, ... }
    """
    if not coin_ids:
        raise ValueError("coin_ids list cannot be empty.")

    if vs_currency.lower() not in SUPPORTED_CURRENCIES:
        raise ValueError(f"Unsupported currency '{vs_currency}'.")

    # --- Cache lookup (60s TTL for live price) ---
    ids_key   = ",".join(sorted(coin_ids))
    cache_key = f"price:{ids_key}:{vs_currency}"
    cached    = _cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"{COINGECKO_BASE_URL}/simple/price"
    params = {
        "ids":              ",".join(coin_ids),
        "vs_currencies":    vs_currency.lower(),
        "include_24hr_change": "true",
        "include_market_cap":  "true",
    }

    logger.info(f"[API] Fetching price → coins={coin_ids}, currency={vs_currency}")

    async with _get_client() as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error(f"CoinGecko HTTP {e.response.status_code}")
            raise RuntimeError(f"CoinGecko API returned {e.response.status_code}: {e.response.text}")
        except httpx.RequestError as e:
            logger.error(f"Network error: {e}")
            raise RuntimeError(f"Network error: {e}")

    data = response.json()
    _cache.set(cache_key, data, ttl=60)  # Live price → shorter 60s cache
    return data


# ---------------------------------------------------------------------------
# 3. Fetch Market Chart (closing prices — used for indicators)
# ---------------------------------------------------------------------------

async def fetch_market_chart(
    coin_id: str = "bitcoin",
    vs_currency: str = "usd",
    days: int = 30,
) -> list[dict]:
    """
    Fetch time-series of closing prices from CoinGecko market chart endpoint.
    Used for SMA / EMA / RSI / MACD calculations.
    Results cached for CACHE_TTL_SECONDS (default 5 minutes).

    Args:
        coin_id:     CoinGecko coin ID
        vs_currency: Quote currency
        days:        Number of past days

    Returns:
        List of { timestamp, price } dicts sorted chronologically
    """
    # --- Cache lookup ---
    cache_key = f"chart:{coin_id}:{vs_currency}:{days}"
    cached    = _cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"{COINGECKO_BASE_URL}/coins/{coin_id}/market_chart"
    params = {
        "vs_currency": vs_currency.lower(),
        "days":        days,
        "interval":    "daily",
    }

    logger.info(f"[API] Fetching market chart → coin={coin_id}, days={days}")

    async with _get_client() as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"CoinGecko API error {e.response.status_code}: {e.response.text}"
            )
        except httpx.RequestError as e:
            raise RuntimeError(f"Network error: {e}")

    raw = response.json()

    # CoinGecko returns aligned arrays for daily data:
    #   "prices":        [[ms, price],  ...]
    #   "total_volumes": [[ms, volume], ...]  ← also extract this
    prices_raw  = raw.get("prices",        [])
    volumes_raw = raw.get("total_volumes", [])

    result: list[dict] = []
    for i, p in enumerate(prices_raw):
        # Safely match volume by index (arrays are aligned by CoinGecko for daily)
        volume = volumes_raw[i][1] if i < len(volumes_raw) else 0.0
        result.append({
            "timestamp": datetime.utcfromtimestamp(p[0] / 1000).isoformat(),
            "price":     p[1],
            "volume":    volume,   # Daily trading volume in USD
        })

    _cache.set(cache_key, result)
    logger.info(f"Fetched {len(result)} price+volume points for '{coin_id}' → cached")
    return result


# ---------------------------------------------------------------------------
# Cache management helpers (exposed for admin/debug use)
# ---------------------------------------------------------------------------

def clear_cache() -> None:
    """Wipe all cached data (call this to force fresh API fetch)."""
    _cache.clear()
    logger.info("Cache cleared.")


def cache_stats() -> dict:
    """Return how many keys are currently in the cache."""
    return {"cached_keys": len(_cache._store)}
