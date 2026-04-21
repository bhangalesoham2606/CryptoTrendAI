"""
CryptoTrend AI – Crypto API Routes
-------------------------------------
Exposes three REST endpoints under /api/v1/:

  GET /prices      → Raw OHLC or closing price data
  GET /indicators  → Computed SMA, EMA, RSI, MACD values
  GET /signals     → Generated BUY / SELL / HOLD signals

All endpoints share common query parameters:
  - coin_id     : CoinGecko coin ID  (default: 'bitcoin')
  - vs_currency : Quote currency     (default: 'usd')
  - days        : Historical window  (default: 30)
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from app.services.data_fetcher import fetch_market_chart, fetch_ohlc, fetch_current_price
from app.services.indicators import compute_all_indicators
from app.services.signal_generator import generate_signals, get_latest_signal

import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Router Definition
# prefix and tags are applied in main.py via include_router()
# ---------------------------------------------------------------------------

router = APIRouter()


# ---------------------------------------------------------------------------
# Shared Query Parameter Defaults
# ---------------------------------------------------------------------------

COIN_DEFAULT     = "bitcoin"
CURRENCY_DEFAULT = "usd"
DAYS_DEFAULT     = 30


# ---------------------------------------------------------------------------
# Helper – Extract closing prices from market chart data
# ---------------------------------------------------------------------------

def _extract_market_data(market_chart: list[dict]) -> tuple[list[float], list[str], list[float]]:
    """
    Splits the market chart list into three aligned lists:
      - prices     : [float, ...]
      - timestamps : [str,   ...]
      - volumes    : [float, ...] (daily trading volume, 0 if unavailable)
    """
    prices     = [entry["price"]          for entry in market_chart]
    timestamps = [entry["timestamp"]      for entry in market_chart]
    volumes    = [entry.get("volume", 0)  for entry in market_chart]  # NEW
    return prices, timestamps, volumes


# ---------------------------------------------------------------------------
# ENDPOINT 1: GET /prices
# Returns OHLC candlestick data + current spot price
# ---------------------------------------------------------------------------

@router.get("/prices", summary="Fetch OHLC and current price data")
async def get_prices(
    coin_id: str = Query(
        default=COIN_DEFAULT,
        description="CoinGecko coin ID (e.g. bitcoin, ethereum, solana)",
    ),
    vs_currency: str = Query(
        default=CURRENCY_DEFAULT,
        description="Quote currency (usd, eur, inr, gbp, btc)",
    ),
    days: int = Query(
        default=DAYS_DEFAULT,
        description="Days of OHLC history. Allowed: 1, 7, 14, 30, 90, 180, 365",
    ),
):
    """
    Returns:
    - **ohlc**: List of candlestick data (timestamp, open, high, low, close)
    - **current**: Live spot price with 24h change and market cap
    """
    logger.info(f"[GET /prices] coin={coin_id}, currency={vs_currency}, days={days}")

    try:
        ohlc_data = await fetch_ohlc(
            coin_id=coin_id,
            vs_currency=vs_currency,
            days=days,
        )
        current_price = await fetch_current_price(
            coin_ids=[coin_id],
            vs_currency=vs_currency,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=f"Upstream error: {str(e)}")

    return {
        "coin_id":     coin_id,
        "vs_currency": vs_currency,
        "days":        days,
        "ohlc":        ohlc_data,
        "current":     current_price.get(coin_id, {}),
    }


# ---------------------------------------------------------------------------
# ENDPOINT 2: GET /indicators
# Returns computed technical indicator values
# ---------------------------------------------------------------------------

@router.get("/indicators", summary="Compute technical indicators (SMA, EMA, RSI, MACD)")
async def get_indicators(
    coin_id: str = Query(
        default=COIN_DEFAULT,
        description="CoinGecko coin ID",
    ),
    vs_currency: str = Query(
        default=CURRENCY_DEFAULT,
        description="Quote currency",
    ),
    days: int = Query(
        default=DAYS_DEFAULT,
        description="Days of price history (minimum 35 recommended for all indicators)",
    ),
    sma_period: int = Query(
        default=20,
        description="SMA rolling window (default: 20)",
        ge=2,
    ),
    ema_short: int = Query(
        default=12,
        description="Short EMA period (default: 12)",
        ge=2,
    ),
    ema_long: int = Query(
        default=26,
        description="Long EMA period (default: 26)",
        ge=2,
    ),
    rsi_period: int = Query(
        default=14,
        description="RSI lookback period (default: 14)",
        ge=2,
    ),
):
    """
    Fetches price history and returns a full indicator series:
    - **sma**: Simple Moving Average
    - **ema_short** / **ema_long**: Exponential Moving Averages
    - **rsi**: Relative Strength Index (0–100)
    - **macd** / **macd_signal** / **macd_histogram**: MACD components
    """
    logger.info(f"[GET /indicators] coin={coin_id}, days={days}")

    # Validate EMA relationship
    if ema_short >= ema_long:
        raise HTTPException(
            status_code=400,
            detail=f"ema_short ({ema_short}) must be less than ema_long ({ema_long}).",
        )

    try:
        market_chart = await fetch_market_chart(
            coin_id=coin_id,
            vs_currency=vs_currency,
            days=days,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=f"Upstream error: {str(e)}")

    if len(market_chart) < ema_long + 10:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Not enough data points ({len(market_chart)}) to compute indicators. "
                f"Try increasing 'days' to at least {ema_long + 10}."
            ),
        )

    prices, timestamps, volumes = _extract_market_data(market_chart)  # Updated

    try:
        indicators = compute_all_indicators(
            prices=prices,
            volumes=volumes,      # NEW: pass volume data for RVOL
            sma_period=sma_period,
            ema_short=ema_short,
            ema_long=ema_long,
            rsi_period=rsi_period,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # Zip into a time-series format for the frontend chart
    series = [
        {
            "timestamp":        timestamps[i],
            "price":            prices[i],
            "volume":           volumes[i],                           # NEW
            "sma":              indicators["sma"][i],
            "ema_short":        indicators["ema_short"][i],
            "ema_long":         indicators["ema_long"][i],
            "rsi":              indicators["rsi"][i],
            "macd":             indicators["macd"][i],
            "macd_signal":      indicators["macd_signal"][i],
            "macd_histogram":   indicators["macd_histogram"][i],
            "relative_volume":  indicators["relative_volume"][i],    # NEW
        }
        for i in range(len(prices))
    ]

    return {
        "coin_id":     coin_id,
        "vs_currency": vs_currency,
        "days":        days,
        "data_points": len(series),
        "series":      series,
    }


# ---------------------------------------------------------------------------
# ENDPOINT 3: GET /signals
# Returns BUY / SELL / HOLD signals + latest active signal
# ---------------------------------------------------------------------------

@router.get("/signals", summary="Generate BUY / SELL / HOLD trading signals")
async def get_signals(
    coin_id: str = Query(
        default=COIN_DEFAULT,
        description="CoinGecko coin ID",
    ),
    vs_currency: str = Query(
        default=CURRENCY_DEFAULT,
        description="Quote currency",
    ),
    days: int = Query(
        default=DAYS_DEFAULT,
        description="Days of historical data",
    ),
    ema_short: int = Query(
        default=12,
        description="Short EMA period for crossover detection",
        ge=2,
    ),
    ema_long: int = Query(
        default=26,
        description="Long EMA period for crossover detection",
        ge=2,
    ),
    rsi_period: int = Query(
        default=14,
        description="RSI lookback period",
        ge=2,
    ),
):
    """
    Returns:
    - **latest_signal**: The most recent BUY / SELL / HOLD with confidence + reason
    - **history**: Full historical signal series with price + timestamp

    Signal Logic:
    - BUY  → Short EMA crosses above Long EMA AND RSI < 70
    - SELL → Short EMA crosses below Long EMA AND RSI > 30
    - HOLD → No crossover or RSI filter blocks the crossover
    """
    logger.info(f"[GET /signals] coin={coin_id}, days={days}, ema={ema_short}/{ema_long}")

    if ema_short >= ema_long:
        raise HTTPException(
            status_code=400,
            detail=f"ema_short ({ema_short}) must be less than ema_long ({ema_long}).",
        )

    # --- Step 1: Fetch price history ---
    try:
        market_chart = await fetch_market_chart(
            coin_id=coin_id,
            vs_currency=vs_currency,
            days=days,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=f"Upstream error: {str(e)}")

    if len(market_chart) < ema_long + 10:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Insufficient data ({len(market_chart)} points). "
                f"Increase 'days' to at least {ema_long + 15}."
            ),
        )

    prices, timestamps, volumes = _extract_market_data(market_chart)  # Updated

    # --- Step 2: Compute indicators (now includes volume/RVOL) ---
    try:
        indicators = compute_all_indicators(
            prices=prices,
            volumes=volumes,       # NEW
            ema_short=ema_short,
            ema_long=ema_long,
            rsi_period=rsi_period,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # --- Step 3: Generate signals (now includes volume confirmation) ---
    try:
        signal_series = generate_signals(
            timestamps=timestamps,
            prices=prices,
            ema_short=indicators["ema_short"],
            ema_long=indicators["ema_long"],
            rsi=indicators["rsi"],
            macd=indicators["macd"],
            macd_signal=indicators["macd_signal"],
            relative_volume=indicators["relative_volume"],  # NEW
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    latest = get_latest_signal(signal_series)

    # --- Step 4: Count signal distribution ---
    distribution = {"BUY": 0, "SELL": 0, "HOLD": 0}
    for s in signal_series:
        distribution[s["signal"]] += 1

    return {
        "coin_id":       coin_id,
        "vs_currency":   vs_currency,
        "days":          days,
        "latest_signal": latest,
        "distribution":  distribution,
        "history":       signal_series,
    }
