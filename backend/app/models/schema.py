"""
CryptoTrend AI – Pydantic Schema Models
-----------------------------------------
Defines all request/response data models used across the API.

Using Pydantic v2 (bundled with FastAPI) for:
  - Automatic validation
  - Serialisation to JSON
  - Auto-generated OpenAPI documentation (Swagger / ReDoc)
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional
from enum import Enum


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class SignalType(str, Enum):
    """Possible trading signal values."""
    BUY  = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class SupportedCurrency(str, Enum):
    """Allowed quote currencies for price conversion."""
    USD = "usd"
    EUR = "eur"
    GBP = "gbp"
    INR = "inr"
    BTC = "btc"


# ---------------------------------------------------------------------------
# OHLC Models
# ---------------------------------------------------------------------------

class OHLCCandle(BaseModel):
    """Represents a single OHLC candlestick data point."""

    timestamp: str = Field(..., description="ISO 8601 UTC timestamp of the candle")
    open:  float   = Field(..., description="Opening price", ge=0)
    high:  float   = Field(..., description="Highest price in the period", ge=0)
    low:   float   = Field(..., description="Lowest price in the period", ge=0)
    close: float   = Field(..., description="Closing price", ge=0)

    model_config = {
        "json_schema_extra": {
            "example": {
                "timestamp": "2024-01-15T00:00:00",
                "open":  42000.0,
                "high":  43500.0,
                "low":   41800.0,
                "close": 43200.0,
            }
        }
    }


class CurrentPriceData(BaseModel):
    """Current spot price data returned alongside OHLC."""

    usd: Optional[float]              = Field(None, description="Current price in USD")
    usd_24h_change: Optional[float]   = Field(None, description="24-hour price change (%)")
    usd_market_cap: Optional[float]   = Field(None, description="Market capitalisation in USD")


class PricesResponse(BaseModel):
    """Response model for GET /api/v1/prices."""

    coin_id:     str              = Field(..., description="CoinGecko coin ID")
    vs_currency: str              = Field(..., description="Quote currency")
    days:        int              = Field(..., description="Days of history fetched")
    ohlc:        list[OHLCCandle] = Field(..., description="OHLC candlestick series")
    current:     dict             = Field(..., description="Live price snapshot with market data")


# ---------------------------------------------------------------------------
# Indicator Models
# ---------------------------------------------------------------------------

class IndicatorPoint(BaseModel):
    """
    One time-series data point containing price + all indicator values.
    Optional fields contain None during the indicator warm-up period.
    """

    timestamp:      str            = Field(..., description="ISO 8601 UTC timestamp")
    price:          float          = Field(..., description="Closing price", ge=0)

    # Moving averages
    sma:            Optional[float] = Field(None, description="Simple Moving Average")
    ema_short:      Optional[float] = Field(None, description="Short-period EMA (default: 12)")
    ema_long:       Optional[float] = Field(None, description="Long-period EMA (default: 26)")

    # Momentum
    rsi:            Optional[float] = Field(None, description="RSI value (0–100)", ge=0, le=100)

    # MACD
    macd:           Optional[float] = Field(None, description="MACD line value")
    macd_signal:    Optional[float] = Field(None, description="MACD signal line")
    macd_histogram: Optional[float] = Field(None, description="MACD histogram (line − signal)")

    model_config = {
        "json_schema_extra": {
            "example": {
                "timestamp":      "2024-01-15T00:00:00",
                "price":          43200.0,
                "sma":            42100.0,
                "ema_short":      42800.0,
                "ema_long":       41500.0,
                "rsi":            58.3,
                "macd":           134.5,
                "macd_signal":    120.2,
                "macd_histogram": 14.3,
            }
        }
    }


class IndicatorsResponse(BaseModel):
    """Response model for GET /api/v1/indicators."""

    coin_id:     str                   = Field(..., description="CoinGecko coin ID")
    vs_currency: str                   = Field(..., description="Quote currency")
    days:        int                   = Field(..., description="Days of history used")
    data_points: int                   = Field(..., description="Number of data points returned")
    series:      list[IndicatorPoint]  = Field(..., description="Time-series of indicator values")


# ---------------------------------------------------------------------------
# Signal Models
# ---------------------------------------------------------------------------

class SignalPoint(BaseModel):
    """
    A single trading signal entry in the historical series.
    """

    timestamp:  str        = Field(..., description="ISO 8601 UTC timestamp")
    price:      float      = Field(..., description="Closing price at this point", ge=0)
    signal:     SignalType = Field(..., description="Trading signal: BUY / SELL / HOLD")
    confidence: int        = Field(..., description="Signal confidence score (0–100)", ge=0, le=100)
    reason:     str        = Field(..., description="Human-readable explanation of the signal")

    model_config = {
        "json_schema_extra": {
            "example": {
                "timestamp":  "2024-01-15T00:00:00",
                "price":      43200.0,
                "signal":     "BUY",
                "confidence": 75,
                "reason":     "Bullish EMA crossover detected. RSI = 48.2 (below overbought threshold of 70).",
            }
        }
    }


class SignalDistribution(BaseModel):
    """Counts of each signal type across the historical window."""

    BUY:  int = Field(..., description="Number of BUY signals",  ge=0)
    SELL: int = Field(..., description="Number of SELL signals", ge=0)
    HOLD: int = Field(..., description="Number of HOLD signals", ge=0)


class SignalsResponse(BaseModel):
    """Response model for GET /api/v1/signals."""

    coin_id:       str                  = Field(..., description="CoinGecko coin ID")
    vs_currency:   str                  = Field(..., description="Quote currency")
    days:          int                  = Field(..., description="Days of history analysed")
    latest_signal: SignalPoint          = Field(..., description="Most recent signal")
    distribution:  SignalDistribution   = Field(..., description="BUY/SELL/HOLD counts")
    history:       list[SignalPoint]    = Field(..., description="Full historical signal series")


# ---------------------------------------------------------------------------
# Health Check Model
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    """Response model for GET / health check."""

    service:  str = Field(..., description="Service name")
    version:  str = Field(..., description="API version string")
    status:   str = Field(..., description="Operational status")

    model_config = {
        "json_schema_extra": {
            "example": {
                "service": "CryptoTrend AI",
                "version": "1.0.0",
                "status":  "operational",
            }
        }
    }


# ---------------------------------------------------------------------------
# Error Model
# ---------------------------------------------------------------------------

class ErrorResponse(BaseModel):
    """Standard error response structure."""

    detail: str = Field(..., description="Human-readable error message")
    code:   Optional[str] = Field(None, description="Machine-readable error code (optional)")
