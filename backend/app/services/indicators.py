"""
CryptoTrend AI – Technical Indicators Service
----------------------------------------------
Implements core time-series technical indicators used
for generating trading signals:

  - SMA   : Simple Moving Average
  - EMA   : Exponential Moving Average
  - RSI   : Relative Strength Index
  - MACD  : Moving Average Convergence Divergence

All functions operate on a plain Python list of closing prices (floats)
and return results as lists or dicts — no external TA library required.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helper – validate price list input
# ---------------------------------------------------------------------------

def _validate_prices(prices: list[float], min_length: int, label: str) -> None:
    """
    Raises ValueError if the price list is too short for the indicator.

    Args:
        prices:     List of closing prices
        min_length: Minimum required number of data points
        label:      Indicator name (for error message clarity)
    """
    if not prices:
        raise ValueError(f"[{label}] Price list cannot be empty.")
    if len(prices) < min_length:
        raise ValueError(
            f"[{label}] Requires at least {min_length} data points, "
            f"got {len(prices)}."
        )


# ---------------------------------------------------------------------------
# 1. SMA – Simple Moving Average
# ---------------------------------------------------------------------------

def calculate_sma(prices: list[float], period: int = 20) -> list[Optional[float]]:
    """
    Calculates the Simple Moving Average over a rolling window.

    Formula:  SMA[i] = mean(prices[i - period + 1 : i + 1])

    Args:
        prices: List of closing prices (chronological order, oldest first)
        period: Rolling window size (default: 20)

    Returns:
        List of SMA values, same length as prices.
        First (period - 1) values are None (insufficient data).
    """
    _validate_prices(prices, min_length=period, label="SMA")

    sma: list[Optional[float]] = [None] * (period - 1)  # warm-up period → None

    for i in range(period - 1, len(prices)):
        window = prices[i - period + 1 : i + 1]       # slice of size = period
        sma.append(round(sum(window) / period, 6))

    logger.debug(f"SMA({period}) computed → {len(sma)} values")
    return sma


# ---------------------------------------------------------------------------
# 2. EMA – Exponential Moving Average
# ---------------------------------------------------------------------------

def calculate_ema(prices: list[float], period: int = 20) -> list[Optional[float]]:
    """
    Calculates the Exponential Moving Average.

    EMA gives more weight to recent prices than SMA.

    Formula:
        multiplier = 2 / (period + 1)
        EMA[0]    = SMA of first `period` prices  (seed value)
        EMA[i]    = (price[i] - EMA[i-1]) * multiplier + EMA[i-1]

    Args:
        prices: List of closing prices (chronological, oldest first)
        period: EMA period (default: 20)

    Returns:
        List of EMA values, same length as prices.
        First (period - 1) values are None.
    """
    _validate_prices(prices, min_length=period, label="EMA")

    multiplier = 2 / (period + 1)

    ema: list[Optional[float]] = [None] * (period - 1)

    # Seed EMA with the SMA of the first `period` prices
    seed = sum(prices[:period]) / period
    ema.append(round(seed, 6))

    # Calculate EMA for the rest of the series
    for i in range(period, len(prices)):
        prev_ema = ema[-1]
        current_ema = (prices[i] - prev_ema) * multiplier + prev_ema
        ema.append(round(current_ema, 6))

    logger.debug(f"EMA({period}) computed → {len(ema)} values")
    return ema


# ---------------------------------------------------------------------------
# 3. RSI – Relative Strength Index
# ---------------------------------------------------------------------------

def calculate_rsi(prices: list[float], period: int = 14) -> list[Optional[float]]:
    """
    Calculates the Relative Strength Index (RSI).

    RSI measures momentum on a 0–100 scale:
      - RSI > 70  → Overbought (potential SELL signal)
      - RSI < 30  → Oversold   (potential BUY signal)

    Formula (Wilder's Smoothed Method):
        RS    = Average Gain / Average Loss over `period` days
        RSI   = 100 - (100 / (1 + RS))

    Args:
        prices: List of closing prices (chronological, oldest first)
        period: RSI lookback period (default: 14)

    Returns:
        List of RSI values, same length as prices.
        First `period` values are None (warm-up).
    """
    _validate_prices(prices, min_length=period + 1, label="RSI")

    # --- Step 1: Calculate daily price changes ---
    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]

    # --- Step 2: Separate gains and losses ---
    gains = [d if d > 0 else 0.0 for d in deltas]
    losses = [abs(d) if d < 0 else 0.0 for d in deltas]

    # --- Step 3: Seed averages using simple mean of first `period` values ---
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    rsi: list[Optional[float]] = [None] * period  # warm-up period → None

    # First real RSI value (index `period` in original prices list)
    if avg_loss == 0:
        rsi.append(100.0)
    else:
        rs = avg_gain / avg_loss
        rsi.append(round(100 - (100 / (1 + rs)), 4))

    # --- Step 4: Wilder's smoothing for remaining values ---
    for i in range(period, len(deltas)):
        gain = gains[i]
        loss = losses[i]

        # Wilder's smoothing: rolling weighted average
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period

        if avg_loss == 0:
            rsi.append(100.0)
        else:
            rs = avg_gain / avg_loss
            rsi.append(round(100 - (100 / (1 + rs)), 4))

    logger.debug(f"RSI({period}) computed → {len(rsi)} values")
    return rsi


# ---------------------------------------------------------------------------
# 4. MACD – Moving Average Convergence Divergence
# ---------------------------------------------------------------------------

def calculate_macd(
    prices: list[float],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> dict:
    """
    Calculates the MACD indicator.

    Components:
      - MACD Line    = EMA(fast) - EMA(slow)
      - Signal Line  = EMA(MACD Line, signal_period)
      - Histogram    = MACD Line - Signal Line

    Interpretation:
      - MACD crosses above Signal → Bullish momentum (BUY hint)
      - MACD crosses below Signal → Bearish momentum (SELL hint)

    Args:
        prices:        List of closing prices
        fast_period:   Short EMA period (default: 12)
        slow_period:   Long  EMA period (default: 26)
        signal_period: Signal line EMA period (default: 9)

    Returns:
        Dict with keys:
          'macd'      → list of MACD line values
          'signal'    → list of signal line values
          'histogram' → list of histogram values
          All lists are the same length as prices; early values are None.
    """
    _validate_prices(prices, min_length=slow_period + signal_period, label="MACD")

    # --- Step 1: Compute fast and slow EMAs ---
    ema_fast = calculate_ema(prices, period=fast_period)   # e.g. EMA(12)
    ema_slow = calculate_ema(prices, period=slow_period)   # e.g. EMA(26)

    # --- Step 2: MACD Line = EMA_fast - EMA_slow ---
    macd_line: list[Optional[float]] = []
    for f, s in zip(ema_fast, ema_slow):
        if f is None or s is None:
            macd_line.append(None)
        else:
            macd_line.append(round(f - s, 6))

    # --- Step 3: Compute Signal Line = EMA(MACD Line, signal_period) ---
    # We can only run EMA on the non-None portion of macd_line
    valid_macd = [(i, v) for i, v in enumerate(macd_line) if v is not None]

    signal_line: list[Optional[float]] = [None] * len(macd_line)
    histogram: list[Optional[float]] = [None] * len(macd_line)

    if len(valid_macd) >= signal_period:
        valid_indices = [i for i, _ in valid_macd]
        valid_values  = [v for _, v in valid_macd]

        signal_ema = calculate_ema(valid_values, period=signal_period)

        # Map signal EMA back to original index positions
        for j, orig_idx in enumerate(valid_indices):
            if signal_ema[j] is not None:
                signal_line[orig_idx] = signal_ema[j]
                histogram[orig_idx] = round(
                    macd_line[orig_idx] - signal_ema[j], 6
                )

    logger.debug(f"MACD({fast_period},{slow_period},{signal_period}) computed")

    return {
        "macd": macd_line,
        "signal": signal_line,
        "histogram": histogram,
    }



# ---------------------------------------------------------------------------
# 5. Relative Volume – how current volume compares to its rolling average
# ---------------------------------------------------------------------------

def calculate_relative_volume(
    volumes:  list[float],
    period:   int = 20,
) -> list[Optional[float]]:
    """
    Computes Relative Volume (RVOL) = current_volume / avg_volume_over_period.

    Interpretation:
      RVOL > 1.5  → Strong volume spike (high conviction signal)
      RVOL > 1.0  → Above-average volume (normal confirmation)
      RVOL > 0.7  → Below-average (signal is weaker)
      RVOL < 0.5  → Very low volume (likely noise — signals should be suppressed)

    Args:
        volumes: List of daily trading volumes (chronological, oldest first)
        period:  Rolling average window (default: 20 days)

    Returns:
        List of RVOL values (same length as volumes). Early values are None.
    """
    if not volumes or len(volumes) < period:
        return [None] * len(volumes)

    # Use SMA of volumes as the rolling average baseline
    vol_sma = calculate_sma(volumes, period=period)

    relative: list[Optional[float]] = []
    for i, (vol, avg) in enumerate(zip(volumes, vol_sma)):
        if avg is None or avg == 0:
            relative.append(None)
        else:
            relative.append(round(vol / avg, 4))

    logger.debug(f"Relative Volume({period}) computed → {len(relative)} values")
    return relative


# ---------------------------------------------------------------------------
# 6. Convenience – Compute All Indicators at Once
# ---------------------------------------------------------------------------

def compute_all_indicators(
    prices:      list[float],
    volumes:     Optional[list[float]] = None,   # NEW: optional volume data
    sma_period:  int = 20,
    ema_short:   int = 12,
    ema_long:    int = 26,
    rsi_period:  int = 14,
    macd_signal: int = 9,
    rvol_period: int = 20,   # Relative volume lookback
) -> dict:
    """
    Runs all indicators on the given price (and optional volume) series.

    Args:
        prices:      List of closing prices
        volumes:     List of daily volumes (optional — enables RVOL)
        sma_period:  SMA window (default: 20)
        ema_short:   Short EMA period (default: 12)
        ema_long:    Long  EMA period (default: 26)
        rsi_period:  RSI lookback (default: 14)
        macd_signal: MACD signal EMA period (default: 9)
        rvol_period: Relative volume lookback (default: 20)

    Returns:
        Dict containing all indicator series. Includes 'relative_volume'
        if volumes were provided, otherwise that key is a list of Nones.
    """
    logger.info(f"Computing all indicators on {len(prices)} price points (volume={'yes' if volumes else 'no'})")

    macd_data = calculate_macd(
        prices,
        fast_period=ema_short,
        slow_period=ema_long,
        signal_period=macd_signal,
    )

    # Relative volume — only if volume data is available
    if volumes and len(volumes) == len(prices):
        relative_volume = calculate_relative_volume(volumes, period=rvol_period)
    else:
        relative_volume = [None] * len(prices)

    return {
        "sma":              calculate_sma(prices, period=sma_period),
        "ema_short":        calculate_ema(prices, period=ema_short),
        "ema_long":         calculate_ema(prices, period=ema_long),
        "rsi":              calculate_rsi(prices, period=rsi_period),
        "macd":             macd_data["macd"],
        "macd_signal":      macd_data["signal"],
        "macd_histogram":   macd_data["histogram"],
        "relative_volume":  relative_volume,     # NEW
    }
