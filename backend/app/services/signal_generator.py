"""
CryptoTrend AI – Improved Signal Generator Service
----------------------------------------------------
Generates high-quality BUY / SELL / HOLD trading signals using a
multi-layer confirmation system to reduce false positives and whipsaws.

IMPROVEMENT LAYERS vs. v1:
  1. Multi-candle crossover confirmation (2 bars required)
  2. MACD histogram mandatory alignment filter (hard gate, not just scoring)
  3. RSI momentum direction check (RSI must be trending correctly)
  4. Minimum EMA separation threshold (filters micro/noise crossovers)
  5. Signal cooldown period (prevents rapid whipsaw flipping)
  6. Minimum confidence gate (weak signals silently downgrade to HOLD)

Signal Rules (all conditions must be met simultaneously):
  ✅ BUY  → 2-bar bullish EMA crossover
            + MACD histogram is positive (bullish momentum)
            + RSI < 70 (not overbought)
            + RSI trending upward
            + EMA gap ≥ min_separation_pct
            + Not in cooldown
  ❌ SELL → 2-bar bearish EMA crossover
            + MACD histogram is negative (bearish momentum)
            + RSI > 30 (not oversold)
            + RSI trending downward
            + EMA gap ≥ min_separation_pct
            + Not in cooldown
  ⏸ HOLD → Any condition above is not met
"""

import logging
from typing import Optional
from enum import Enum

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Signal Enum
# ---------------------------------------------------------------------------

class Signal(str, Enum):
    BUY  = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


# ---------------------------------------------------------------------------
# Signal Configuration – centralised, easy to tune without touching logic
# ---------------------------------------------------------------------------

class SignalConfig:
    """
    All tunable thresholds in one place.
    Change these values to adjust signal sensitivity.
    """

    # RSI thresholds
    RSI_OVERBOUGHT:   float = 68     # Tightened from 70 to reduce late BUYs
    RSI_OVERSOLD:     float = 32     # Tightened from 30 to reduce late SELLs
    RSI_NEUTRAL_HIGH: float = 60     # RSI above this = losing bullish momentum
    RSI_NEUTRAL_LOW:  float = 40     # RSI below this = losing bearish momentum

    # EMA gap: minimum % separation of short and long EMAs to count as a valid crossover
    MIN_EMA_SEPARATION_PCT: float = 0.10  # 0.10% minimum gap

    # Multi-bar confirmation: how many consecutive candles must confirm the crossover
    CONFIRMATION_BARS: int = 2   # 2 consecutive bars required

    # Signal cooldown: after a BUY or SELL, ignore the same signal for N candles
    COOLDOWN_BARS: int = 5       # 5-candle cooldown window

    # Minimum confidence: signals below this score are silently downgraded to HOLD
    MIN_CONFIDENCE: int = 40     # Weak signals are discarded

    # ── NEW: Volume confirmation (Layer 9) ──────────────────────────────────
    # Minimum relative volume to allow a signal (below = very low volume → block)
    MIN_RELATIVE_VOLUME: float = 0.50   # Hard block if RVOL < 0.5 (50% of average)
    # Minimum RVOL for "normal" confirmation (below this = weak, reduces confidence)
    NORMAL_RELATIVE_VOLUME: float = 0.80

    # ── NEW: MACD histogram momentum (Layer 8) ──────────────────────────────
    # How many bars to look back when checking whether histogram is accelerating
    MACD_MOMENTUM_LOOKBACK: int = 2  # Compare histogram[i] vs histogram[i-2]


# ---------------------------------------------------------------------------
# Helper – MACD histogram momentum direction (Layer 8)
# ---------------------------------------------------------------------------

def _macd_momentum_direction(
    macd_histogram: list[Optional[float]],
    current_idx:    int,
    lookback:       int = 2,
) -> Optional[str]:
    """
    Determines whether the MACD histogram is accelerating or decelerating.

    We compare the absolute magnitude of the histogram at the current bar
    vs. `lookback` bars ago:
      - Growing absolute value → momentum is ACCELERATING (stronger conviction)
      - Shrinking absolute value → momentum is DECELERATING (fading move)

    Args:
        macd_histogram: Full histogram series (can contain None in warm-up)
        current_idx:    Current candle index
        lookback:       Bars to look back (default: 2)

    Returns:
        'accelerating' | 'decelerating' | 'flat' | None
    """
    if current_idx < lookback:
        return None

    curr = macd_histogram[current_idx]
    prev = macd_histogram[current_idx - lookback]

    if curr is None or prev is None:
        return None

    diff = abs(curr) - abs(prev)

    if diff > 0.5:    # Threshold prevents noise from triggering direction change
        return "accelerating"
    if diff < -0.5:
        return "decelerating"
    return "flat"


# ---------------------------------------------------------------------------
# Helper – Volume classification from relative volume value (Layer 9)
# ---------------------------------------------------------------------------

def _classify_volume(relative_volume: Optional[float]) -> str:
    """
    Classifies a relative volume value into a strength category.

    Args:
        relative_volume: RVOL = current_volume / avg_volume_20d
                         (None if volume data is unavailable)

    Returns:
        'strong'    → RVOL >= 1.5  (50%+ above average — high conviction)
        'above_avg' → RVOL >= 1.0  (at or above average)
        'below_avg' → RVOL >= 0.5  (below average — weaker signal)
        'very_low'  → RVOL <  0.5  (noise territory — block signal)
        'unknown'   → No volume data available (don't block, treat as neutral)
    """
    if relative_volume is None:
        return "unknown"
    if relative_volume >= 1.5:
        return "strong"
    if relative_volume >= 1.0:
        return "above_avg"
    if relative_volume >= 0.5:
        return "below_avg"
    return "very_low"


# ---------------------------------------------------------------------------
# Helper – EMA relative gap percentage
# ---------------------------------------------------------------------------

def _ema_gap_pct(ema_short: float, ema_long: float) -> float:
    """
    Computes the percentage gap between short and long EMA.
    Used to filter micro-crossovers in choppy, sideways markets.

    Formula:  |EMA_short - EMA_long| / EMA_long * 100

    Returns:
        Gap as a percentage (always ≥ 0)
    """
    if ema_long == 0:
        return 0.0
    return abs(ema_short - ema_long) / abs(ema_long) * 100


# ---------------------------------------------------------------------------
# Helper – Detect multi-bar EMA crossover
# ---------------------------------------------------------------------------

def _detect_crossover(
    ema_short_series: list[Optional[float]],
    ema_long_series:  list[Optional[float]],
    current_idx:      int,
    confirmation_bars: int,
) -> Optional[str]:
    """
    Detects a confirmed EMA crossover requiring N consecutive bars of agreement.

    A single-bar crossover is too noisy. We require:
      - Bar[i-N-1]: short EMA was on the opposite side (the cross point)
      - Bar[i-N] to Bar[i]: short EMA consistently on the new side

    Args:
        ema_short_series:  Full short EMA history
        ema_long_series:   Full long  EMA history
        current_idx:       Index of the current candle
        confirmation_bars: Number of bars required to confirm

    Returns:
        'bullish' | 'bearish' | None
    """
    # Need at least confirmation_bars + 1 valid values
    required = confirmation_bars + 1
    if current_idx < required:
        return None

    # Check all confirmation bars are non-None
    indices = list(range(current_idx - confirmation_bars, current_idx + 1))
    for idx in indices:
        if ema_short_series[idx] is None or ema_long_series[idx] is None:
            return None

    # The bar BEFORE the crossover window (the "opposite side" reference)
    pre_idx = current_idx - confirmation_bars - 1
    if pre_idx < 0:
        return None
    if ema_short_series[pre_idx] is None or ema_long_series[pre_idx] is None:
        return None

    pre_short = ema_short_series[pre_idx]
    pre_long  = ema_long_series[pre_idx]

    # All confirmation bars must maintain the new crossover direction
    curr_shorts = [ema_short_series[i] for i in indices]
    curr_longs  = [ema_long_series[i]  for i in indices]

    # --- Bullish crossover check ---
    # Before: short ≤ long  |  All confirmation bars: short > long
    if pre_short <= pre_long:
        if all(s > l for s, l in zip(curr_shorts, curr_longs)):
            return "bullish"

    # --- Bearish crossover check ---
    # Before: short ≥ long  |  All confirmation bars: short < long
    if pre_short >= pre_long:
        if all(s < l for s, l in zip(curr_shorts, curr_longs)):
            return "bearish"

    return None


# ---------------------------------------------------------------------------
# Helper – RSI momentum direction
# ---------------------------------------------------------------------------

def _rsi_trending(
    rsi_series: list[Optional[float]],
    current_idx: int,
    lookback: int = 3,
) -> Optional[str]:
    """
    Determines if RSI is trending upward or downward over the last N bars.
    Uses a simple linear comparison: is RSI[now] > RSI[now - lookback]?

    Args:
        rsi_series:  Full RSI history
        current_idx: Current candle index
        lookback:    Bars to look back for trend direction (default: 3)

    Returns:
        'up' | 'down' | 'flat' | None (if data unavailable)
    """
    if current_idx < lookback:
        return None

    rsi_now  = rsi_series[current_idx]
    rsi_prev = rsi_series[current_idx - lookback]

    if rsi_now is None or rsi_prev is None:
        return None

    diff = rsi_now - rsi_prev

    if diff > 1.5:     # Threshold to avoid treating tiny moves as "trending"
        return "up"
    if diff < -1.5:
        return "down"
    return "flat"


# ---------------------------------------------------------------------------
# Helper – Compute confidence score (improved v2)
# ---------------------------------------------------------------------------

def _compute_confidence(
    crossover:          str,
    rsi:                float,
    rsi_trend:          Optional[str],
    macd_histogram:     Optional[float],
    macd_momentum:      Optional[str],   # NEW: 'accelerating'|'decelerating'|'flat'
    ema_gap_pct:        float,
    confirmation_bars:  int,
    volume_class:       str = "unknown",  # NEW: from _classify_volume()
) -> int:
    """
    Multi-factor confidence scoring (0–100).

    Factors:
      - Base score for confirmed multi-bar crossover
      - RSI zone strength + RSI trend alignment
      - MACD histogram magnitude + momentum direction
      - EMA separation strength
      - Volume strength (relative volume)

    Args:
        crossover:         'bullish' or 'bearish'
        rsi:               Current RSI value
        rsi_trend:         'up' | 'down' | 'flat' | None
        macd_histogram:    Current MACD histogram value (line − signal)
        macd_momentum:     Is histogram accelerating or decelerating?
        ema_gap_pct:       EMA separation as a percentage
        confirmation_bars: How many bars confirmed (higher = more confidence)
        volume_class:      Volume strength category from _classify_volume()

    Returns:
        Clamped integer score (0–100)
    """
    # Base score scales with number of confirmation bars
    score = 35 + (confirmation_bars * 5)   # 2 bars → 45 base

    if crossover == "bullish":
        # --- RSI zone contribution ---
        if rsi < 30:
            score += 25       # Deeply oversold = strong BUY conviction
        elif rsi < 45:
            score += 15
        elif rsi < 55:
            score += 5
        elif rsi > SignalConfig.RSI_OVERBOUGHT:
            score -= 25       # Overbought zone — contradicts BUY

        # --- RSI momentum alignment ---
        if rsi_trend == "up":
            score += 10       # RSI rising = momentum aligned with BUY
        elif rsi_trend == "down":
            score -= 10       # RSI falling = momentum contradicts BUY

        # --- MACD histogram contribution ---
        if macd_histogram is not None:
            if macd_histogram > 0:
                score += 10   # Positive histogram confirms bullish momentum
                if macd_histogram > 50:
                    score += 5   # Strong histogram = extra conviction
            else:
                score -= 8    # Negative histogram weakens BUY

        # --- MACD momentum direction (Layer 8) ---
        if macd_momentum == "accelerating":
            score += 12   # Histogram growing → strengthening bullish momentum
        elif macd_momentum == "decelerating":
            score -= 8    # Histogram shrinking → move may be exhausted

    elif crossover == "bearish":
        # --- RSI zone contribution ---
        if rsi > 70:
            score += 25       # Deeply overbought = strong SELL conviction
        elif rsi > 55:
            score += 15
        elif rsi > 45:
            score += 5
        elif rsi < SignalConfig.RSI_OVERSOLD:
            score -= 25       # Oversold zone — contradicts SELL

        # --- RSI momentum alignment ---
        if rsi_trend == "down":
            score += 10       # RSI falling = momentum aligned with SELL
        elif rsi_trend == "up":
            score -= 10       # RSI rising = momentum contradicts SELL

        # --- MACD histogram contribution ---
        if macd_histogram is not None:
            if macd_histogram < 0:
                score += 10   # Negative histogram confirms bearish momentum
                if macd_histogram < -50:
                    score += 5   # Strong negative histogram = extra conviction
            else:
                score -= 8    # Positive histogram weakens SELL

        # --- MACD momentum direction (Layer 8) ---
        if macd_momentum == "accelerating":
            score += 12   # Histogram magnitude growing → strengthening bearish momentum
        elif macd_momentum == "decelerating":
            score -= 8    # Declining magnitude → sell pressure fading


    if ema_gap_pct >= 1.0:
        score += 10
    elif ema_gap_pct >= 0.5:
        score += 5
    elif ema_gap_pct < SignalConfig.MIN_EMA_SEPARATION_PCT:
        score -= 15

    # --- Volume strength contribution (Layer 9 contribution) --- NEW
    if volume_class == "strong":
        score += 15      # High-volume breakout = strong conviction
    elif volume_class == "above_avg":
        score += 7       # Normal volume = small boost
    elif volume_class == "below_avg":
        score -= 8       # Below-average volume = weaker signal
    elif volume_class == "very_low":
        score -= 20      # Very low volume = likely false signal (hard block happens in Layer 9)
    # "unknown" → no adjustment (volume data not available)

    return max(0, min(100, score))


# ---------------------------------------------------------------------------
# Core – Generate Full Signal Series
# ---------------------------------------------------------------------------

def generate_signals(
    timestamps:       list[str],
    prices:           list[float],
    ema_short:        list[Optional[float]],
    ema_long:         list[Optional[float]],
    rsi:              list[Optional[float]],
    macd:             list[Optional[float]],
    macd_signal:      list[Optional[float]],
    relative_volume:  Optional[list[Optional[float]]] = None,  # NEW: RVOL series
    config:           SignalConfig = SignalConfig(),
) -> list[dict]:
    """
    Generates a high-quality signal for every candle in the series.

    Multi-layer confirmation pipeline per candle:
      Layer 1 → Multi-bar EMA crossover confirmation
      Layer 2 → Minimum EMA separation (noise filter)
      Layer 3 → MACD histogram hard alignment gate
      Layer 4 → RSI zone filter (not overbought for BUY, not oversold for SELL)
      Layer 5 → RSI momentum direction alignment
      Layer 6 → Signal cooldown enforcement
      Layer 7 → Minimum confidence gate
      Layer 8 → MACD histogram momentum direction (accelerating vs decelerating)  ← NEW
      Layer 9 → Volume spike confirmation (blocks very-low-volume signals)        ← NEW

    Args:
        timestamps:  ISO timestamp strings (aligned with all other lists)
        prices:      Closing prices
        ema_short:   Short EMA series
        ema_long:    Long  EMA series
        rsi:         RSI series
        macd:        MACD line series
        macd_signal: MACD signal line series
        config:      SignalConfig instance (tunable thresholds)

    Returns:
        List of signal dicts with: timestamp, price, signal, confidence, reason
    """
    n = len(prices)
    results: list[dict] = []

    # --- Validate all series have equal length ---
    for name, series in [
        ("timestamps",  timestamps),
        ("ema_short",   ema_short),
        ("ema_long",    ema_long),
        ("rsi",         rsi),
        ("macd",        macd),
        ("macd_signal", macd_signal),
    ]:
        if len(series) != n:
            raise ValueError(
                f"Series length mismatch: 'prices' has {n} points but '{name}' has {len(series)}."
            )

    logger.info(f"Generating improved signals for {n} candles (cooldown={config.COOLDOWN_BARS}, confirm={config.CONFIRMATION_BARS}, volume={'yes' if relative_volume else 'no'})")

    # Cooldown tracking: {Signal: candle_index_of_last_signal}
    last_signal_idx: dict[str, int] = {"BUY": -999, "SELL": -999}

    # Compute MACD histogram: line − signal (None-safe)
    macd_histogram: list[Optional[float]] = [
        round(macd[i] - macd_signal[i], 6)
        if (macd[i] is not None and macd_signal[i] is not None)
        else None
        for i in range(n)
    ]

    # Normalise relative_volume to list of Nones if not provided
    rvol: list[Optional[float]] = relative_volume if relative_volume else [None] * n

    for i in range(n):

        # ── Default HOLD output ──
        hold_output = {
            "timestamp":  timestamps[i],
            "price":      prices[i],
            "signal":     Signal.HOLD,
            "confidence": 0,
            "reason":     "No confirmed signal. Market is in consolidation.",
        }

        rsi_curr  = rsi[i]
        macd_hist = macd_histogram[i]
        es_curr   = ema_short[i]
        el_curr   = ema_long[i]
        rvol_curr = rvol[i] if i < len(rvol) else None

        # Skip if core indicators are not ready (warm-up period)
        if rsi_curr is None or es_curr is None or el_curr is None:
            hold_output["reason"] = "Indicator warm-up period — insufficient data."
            results.append(hold_output)
            continue

        # ── Layer 1: Multi-bar EMA crossover detection ──
        crossover = _detect_crossover(
            ema_short_series=ema_short,
            ema_long_series=ema_long,
            current_idx=i,
            confirmation_bars=config.CONFIRMATION_BARS,
        )

        if crossover is None:
            hold_output["reason"] = "No confirmed EMA crossover (requires multi-bar confirmation)."
            results.append(hold_output)
            continue

        # ── Layer 2: Minimum EMA separation (noise filter) ──
        gap_pct = _ema_gap_pct(es_curr, el_curr)
        if gap_pct < config.MIN_EMA_SEPARATION_PCT:
            hold_output["reason"] = (
                f"EMA crossover detected but gap ({gap_pct:.3f}%) is below "
                f"minimum threshold ({config.MIN_EMA_SEPARATION_PCT}%). Likely noise."
            )
            results.append(hold_output)
            continue

        # ── Layer 3: MACD histogram hard alignment gate ──
        if macd_hist is not None:
            if crossover == "bullish" and macd_hist <= 0:
                hold_output["reason"] = (
                    f"Bullish EMA crossover found but MACD histogram ({macd_hist:.2f}) "
                    f"is negative — momentum not confirmed."
                )
                results.append(hold_output)
                continue

            if crossover == "bearish" and macd_hist >= 0:
                hold_output["reason"] = (
                    f"Bearish EMA crossover found but MACD histogram ({macd_hist:.2f}) "
                    f"is positive — momentum not confirmed."
                )
                results.append(hold_output)
                continue

        # ── Layer 4: RSI zone filter ──
        if crossover == "bullish" and rsi_curr >= config.RSI_OVERBOUGHT:
            hold_output["reason"] = (
                f"Bullish crossover suppressed: RSI = {rsi_curr:.1f} "
                f"is overbought (≥ {config.RSI_OVERBOUGHT})."
            )
            results.append(hold_output)
            continue

        if crossover == "bearish" and rsi_curr <= config.RSI_OVERSOLD:
            hold_output["reason"] = (
                f"Bearish crossover suppressed: RSI = {rsi_curr:.1f} "
                f"is oversold (≤ {config.RSI_OVERSOLD})."
            )
            results.append(hold_output)
            continue

        # ── Layer 5: RSI momentum direction alignment ──
        rsi_trend = _rsi_trending(rsi, i, lookback=3)

        if crossover == "bullish" and rsi_trend == "down":
            hold_output["reason"] = (
                f"Bullish crossover found but RSI is trending downward "
                f"(RSI={rsi_curr:.1f}) — divergence detected, signal suppressed."
            )
            results.append(hold_output)
            continue

        if crossover == "bearish" and rsi_trend == "up":
            hold_output["reason"] = (
                f"Bearish crossover found but RSI is trending upward "
                f"(RSI={rsi_curr:.1f}) — divergence detected, signal suppressed."
            )
            results.append(hold_output)
            continue

        # ── Layer 6: Signal cooldown enforcement ──
        sig_label = "BUY" if crossover == "bullish" else "SELL"
        bars_since_last = i - last_signal_idx[sig_label]

        if bars_since_last < config.COOLDOWN_BARS:
            hold_output["reason"] = (
                f"{sig_label} signal suppressed: cooldown active "
                f"({bars_since_last}/{config.COOLDOWN_BARS} bars since last {sig_label})."
            )
            results.append(hold_output)
            continue

        # ── Layer 8: MACD histogram momentum direction ── NEW
        macd_momentum = _macd_momentum_direction(
            macd_histogram, i, lookback=config.MACD_MOMENTUM_LOOKBACK
        )
        # Note: decelerating MACD does NOT hard-block — it reduces confidence.
        # This preserves valid signals even when momentum is tapering slightly.

        # ── Layer 9: Volume spike confirmation ── NEW
        vol_class = _classify_volume(rvol_curr)

        if vol_class == "very_low":
            hold_output["reason"] = (
                f"{sig_label} signal suppressed: volume is very low "
                f"(RVOL={rvol_curr:.2f if rvol_curr else 'N/A'} < "
                f"{config.MIN_RELATIVE_VOLUME}). Likely noise — no institutional interest."
            )
            results.append(hold_output)
            continue

        # ── Compute confidence score (now includes volume + momentum) ──
        confidence = _compute_confidence(
            crossover=crossover,
            rsi=rsi_curr,
            rsi_trend=rsi_trend,
            macd_histogram=macd_hist,
            macd_momentum=macd_momentum,      # NEW
            ema_gap_pct=gap_pct,
            confirmation_bars=config.CONFIRMATION_BARS,
            volume_class=vol_class,            # NEW
        )

        # ── Layer 7: Minimum confidence gate ──
        if confidence < config.MIN_CONFIDENCE:
            hold_output["reason"] = (
                f"Signal confidence ({confidence}%) below minimum threshold "
                f"({config.MIN_CONFIDENCE}%). Downgraded to HOLD."
            )
            results.append(hold_output)
            continue

        # ── All layers passed → emit signal ──
        last_signal_idx[sig_label] = i
        signal_type = Signal.BUY if crossover == "bullish" else Signal.SELL

        vol_str  = f"{rvol_curr:.2f}x avg" if rvol_curr is not None else "N/A"
        hist_str = f"{macd_hist:.2f}" if macd_hist is not None else "N/A"
        reason = (
            f"{'Bullish' if crossover == 'bullish' else 'Bearish'} signal confirmed across "
            f"{config.CONFIRMATION_BARS} bars. "
            f"EMA gap = {gap_pct:.2f}%. "
            f"RSI = {rsi_curr:.1f} (trending {rsi_trend or 'flat'}). "
            f"MACD histogram = {hist_str} ({macd_momentum or 'unknown'} momentum). "
            f"Volume = {vol_str} ({vol_class})."
        )

        results.append({
            "timestamp":  timestamps[i],
            "price":      prices[i],
            "signal":     signal_type,
            "confidence": confidence,
            "reason":     reason,
        })

    # Summary log
    counts = {s.value: 0 for s in Signal}
    for r in results:
        counts[r["signal"]] += 1
    logger.info(f"Improved signal summary → {counts}")

    return results


# ---------------------------------------------------------------------------
# Convenience – Get the Latest Signal Only
# ---------------------------------------------------------------------------

def get_latest_signal(signals: list[dict]) -> dict:
    """
    Returns the most recent signal from the generated series.
    Useful for the dashboard's 'current signal' card.

    Args:
        signals: Output from generate_signals()

    Returns:
        The last dict in the signal list, or a default HOLD if empty.
    """
    if not signals:
        return {
            "timestamp":  None,
            "price":      None,
            "signal":     Signal.HOLD,
            "confidence": 0,
            "reason":     "No signal data available.",
        }
    return signals[-1]


# ---------------------------------------------------------------------------
# Convenience – Get Latest Actionable (non-HOLD) Signal
# ---------------------------------------------------------------------------

def get_latest_actionable_signal(signals: list[dict]) -> dict:
    """
    Scans backward through the signal series and returns the most
    recent BUY or SELL signal (skipping HOLDs).

    Useful for the dashboard to show the last meaningful action taken.

    Args:
        signals: Output from generate_signals()

    Returns:
        Most recent BUY or SELL dict, or a HOLD if none found.
    """
    for s in reversed(signals):
        if s["signal"] in (Signal.BUY, Signal.SELL):
            return s

    return {
        "timestamp":  None,
        "price":      None,
        "signal":     Signal.HOLD,
        "confidence": 0,
        "reason":     "No actionable BUY or SELL signal found in history.",
    }
