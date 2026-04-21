/**
 * CryptoTrend AI – API Service
 * --------------------------------
 * Centralised Axios instance that communicates with the FastAPI backend.
 * All endpoints are prefixed with /api/v1 (proxied via Vite in dev).
 */

import axios from 'axios'

// ---------------------------------------------------------------------------
// Axios base instance
// ---------------------------------------------------------------------------

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 20000,  // 20s timeout (CoinGecko can be slow on free tier)
  headers: {
    'Content-Type': 'application/json',
    'Accept':       'application/json',
  },
})

// ---------------------------------------------------------------------------
// Response interceptor – extract data, normalise errors
// ---------------------------------------------------------------------------

api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const message =
      error?.response?.data?.detail ||
      error?.message ||
      'An unexpected error occurred.'
    return Promise.reject(new Error(message))
  }
)

// ---------------------------------------------------------------------------
// API Functions
// ---------------------------------------------------------------------------

/**
 * Fetch OHLC price data + current spot price.
 *
 * @param {string} coinId       - CoinGecko coin ID (e.g. 'bitcoin')
 * @param {string} vsCurrency   - Quote currency    (e.g. 'usd')
 * @param {number} days         - Days of history   (e.g. 30)
 * @returns {Promise<Object>}   - { coin_id, vs_currency, days, ohlc[], current }
 */
export async function fetchPrices(coinId = 'bitcoin', vsCurrency = 'usd', days = 30) {
  return api.get('/prices', {
    params: { coin_id: coinId, vs_currency: vsCurrency, days },
  })
}

/**
 * Fetch computed technical indicators (SMA, EMA, RSI, MACD).
 *
 * @param {string} coinId       - CoinGecko coin ID
 * @param {string} vsCurrency   - Quote currency
 * @param {number} days         - Days of history
 * @param {Object} periods      - Optional custom periods: { smaperiod, emaShort, emaLong, rsiPeriod }
 * @returns {Promise<Object>}   - { coin_id, days, data_points, series[] }
 */
export async function fetchIndicators(
  coinId     = 'bitcoin',
  vsCurrency = 'usd',
  days       = 60,
  periods    = {}
) {
  const { smaPeriod = 20, emaShort = 12, emaLong = 26, rsiPeriod = 14 } = periods
  return api.get('/indicators', {
    params: {
      coin_id:      coinId,
      vs_currency:  vsCurrency,
      days,
      sma_period:   smaPeriod,
      ema_short:    emaShort,
      ema_long:     emaLong,
      rsi_period:   rsiPeriod,
    },
  })
}

/**
 * Fetch generated BUY / SELL / HOLD signals.
 *
 * @param {string} coinId       - CoinGecko coin ID
 * @param {string} vsCurrency   - Quote currency
 * @param {number} days         - Days of history
 * @param {Object} periods      - Optional custom EMA + RSI periods
 * @returns {Promise<Object>}   - { latest_signal, distribution, history[] }
 */
export async function fetchSignals(
  coinId     = 'bitcoin',
  vsCurrency = 'usd',
  days       = 60,
  periods    = {}
) {
  const { emaShort = 12, emaLong = 26, rsiPeriod = 14 } = periods
  return api.get('/signals', {
    params: {
      coin_id:     coinId,
      vs_currency: vsCurrency,
      days,
      ema_short:   emaShort,
      ema_long:    emaLong,
      rsi_period:  rsiPeriod,
    },
  })
}

// ---------------------------------------------------------------------------
// Supported coins list (static – avoids extra API calls)
// ---------------------------------------------------------------------------

export const SUPPORTED_COINS = [
  { id: 'bitcoin',   label: 'Bitcoin',  symbol: 'BTC' },
  { id: 'ethereum',  label: 'Ethereum', symbol: 'ETH' },
  { id: 'solana',    label: 'Solana',   symbol: 'SOL' },
  { id: 'binancecoin', label: 'BNB',    symbol: 'BNB' },
  { id: 'ripple',    label: 'XRP',      symbol: 'XRP' },
  { id: 'cardano',   label: 'Cardano',  symbol: 'ADA' },
  { id: 'avalanche-2', label: 'Avalanche', symbol: 'AVAX' },
  { id: 'dogecoin',  label: 'Dogecoin', symbol: 'DOGE' },
]

export const SUPPORTED_DAYS = [7, 14, 30, 60, 90, 180]

export default api
