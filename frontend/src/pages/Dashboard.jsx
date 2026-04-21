/**
 * Dashboard – Main page component.
 * Orchestrates data fetching and lays out all UI panels:
 *   - Stats row (price, market cap, 24h change, signal distribution)
 *   - Signal card (latest BUY/SELL/HOLD)
 *   - Chart panel (price, RSI, MACD tabs)
 *   - Signal history table
 */

import { useState, useEffect, useCallback } from 'react'
import { fetchIndicators, fetchSignals, fetchPrices, SUPPORTED_COINS } from '../services/api'
import SignalCard from '../components/SignalCard'
import Chart from '../components/Chart'
import {
  DollarSign, BarChart2, TrendingUp, TrendingDown,
  Minus, RefreshCw, AlertTriangle,
} from 'lucide-react'
import clsx from 'clsx'

// ---------------------------------------------------------------------------
// Stat tile component
// ---------------------------------------------------------------------------

function StatTile({ label, value, sub, icon: Icon, color = 'text-slate-200', loading }) {
  return (
    <div className="glass-card p-5 flex items-start gap-4 animate-slide-up">
      <div className={clsx('p-2.5 rounded-xl bg-white/[0.04] border border-white/[0.07]', color)}>
        <Icon className="w-5 h-5" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="stat-label mb-1">{label}</p>
        {loading
          ? <div className="skeleton h-6 w-28" />
          : <p className={clsx('stat-value', color)}>{value ?? '—'}</p>
        }
        {sub && !loading && <p className="text-xs text-slate-500 mt-0.5">{sub}</p>}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Signal distribution pills
// ---------------------------------------------------------------------------

function DistributionBar({ distribution, total }) {
  if (!distribution || total === 0) return null
  const pct = (k) => ((distribution[k] || 0) / total * 100).toFixed(1)
  return (
    <div className="glass-card p-5 animate-slide-up">
      <p className="stat-label mb-3">Signal Distribution</p>
      <div className="flex gap-3 mb-3">
        {[
          { key: 'BUY',  cls: 'bg-emerald-500', label: 'Buy'  },
          { key: 'SELL', cls: 'bg-red-500',      label: 'Sell' },
          { key: 'HOLD', cls: 'bg-amber-500',    label: 'Hold' },
        ].map(({ key, cls, label }) => (
          <div key={key} className="flex-1 text-center">
            <p className="text-lg font-bold font-mono text-white">{distribution[key] ?? 0}</p>
            <p className="text-[10px] text-slate-500 uppercase tracking-wider">{label}</p>
          </div>
        ))}
      </div>
      {/* Stacked bar */}
      <div className="flex h-2 rounded-full overflow-hidden gap-0.5">
        <div className="bg-emerald-500 rounded-l-full transition-all duration-700" style={{ width: `${pct('BUY')}%`  }} />
        <div className="bg-red-500 transition-all duration-700"                    style={{ width: `${pct('SELL')}%` }} />
        <div className="bg-amber-500 rounded-r-full transition-all duration-700"   style={{ width: `${pct('HOLD')}%` }} />
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Signal history table row
// ---------------------------------------------------------------------------

const SIG_STYLE = {
  BUY:  { badge: 'badge-buy',  icon: TrendingUp   },
  SELL: { badge: 'badge-sell', icon: TrendingDown  },
  HOLD: { badge: 'badge-hold', icon: Minus         },
}

function HistoryTable({ history, loading }) {
  const rows = (history || []).filter(h => h.signal !== 'HOLD').slice(-20).reverse()

  return (
    <div className="glass-card p-6 animate-slide-up">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold text-slate-200">Recent Actionable Signals</h2>
        <span className="text-xs text-slate-500">(Last 20 non-HOLD)</span>
      </div>

      {loading ? (
        <div className="space-y-2">
          {[...Array(5)].map((_, i) => <div key={i} className="skeleton h-10 w-full" />)}
        </div>
      ) : rows.length === 0 ? (
        <p className="text-slate-500 text-sm text-center py-8">
          No actionable signals in this period. Try increasing the days range.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left border-b border-white/[0.06]">
                {['Date', 'Signal', 'Price', 'Confidence', 'Reason'].map(h => (
                  <th key={h} className="pb-3 pr-4 text-xs font-semibold uppercase tracking-wider text-slate-500">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.04]">
              {rows.map((row, i) => {
                const meta = SIG_STYLE[row.signal] || SIG_STYLE.HOLD
                const Icon = meta.icon
                return (
                  <tr key={i} className="hover:bg-white/[0.02] transition-colors">
                    <td className="py-3 pr-4 font-mono text-slate-400 text-xs whitespace-nowrap">
                      {new Date(row.timestamp).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: '2-digit' })}
                    </td>
                    <td className="py-3 pr-4">
                      <span className={meta.badge}>
                        <Icon className="w-3 h-3" />
                        {row.signal}
                      </span>
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-200">
                      ${Number(row.price).toLocaleString('en-US', { maximumFractionDigits: 0 })}
                    </td>
                    <td className="py-3 pr-4">
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 bg-white/[0.06] rounded-full overflow-hidden">
                          <div
                            className={clsx('h-full rounded-full', row.signal === 'BUY' ? 'bg-emerald-500' : 'bg-red-500')}
                            style={{ width: `${row.confidence}%` }}
                          />
                        </div>
                        <span className="text-xs font-mono text-slate-400">{row.confidence}%</span>
                      </div>
                    </td>
                    <td className="py-3 text-slate-500 text-xs max-w-xs truncate" title={row.reason}>
                      {row.reason}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Dashboard page
// ---------------------------------------------------------------------------

export default function Dashboard({ coinId, days }) {
  const [priceData,     setPriceData]     = useState(null)
  const [indicatorData, setIndicatorData] = useState(null)
  const [signalData,    setSignalData]    = useState(null)
  const [loading,       setLoading]       = useState(false)
  const [error,         setError]         = useState(null)
  const [lastUpdated,   setLastUpdated]   = useState(null)

  const coin = SUPPORTED_COINS.find(c => c.id === coinId)

  // ---------------------------------------------------------------------------
  // Load all data in parallel
  // ---------------------------------------------------------------------------
  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)

    try {
      const effectiveDays = Math.max(days, 60) // Need at least 60d for MACD warm-up

      const [prices, indicators, signals] = await Promise.all([
        fetchPrices(coinId, 'usd', 30),
        fetchIndicators(coinId, 'usd', effectiveDays),
        fetchSignals(coinId, 'usd', effectiveDays),
      ])

      setPriceData(prices)
      setIndicatorData(indicators)
      setSignalData(signals)
      setLastUpdated(new Date())
    } catch (err) {
      setError(err.message || 'Failed to fetch data. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }, [coinId, days])

  // Auto-load when coin or days changes
  useEffect(() => { loadData() }, [loadData])

  // ---------------------------------------------------------------------------
  // Derived display values
  // ---------------------------------------------------------------------------
  const currentPrice   = priceData?.current
  const usdPrice       = currentPrice?.usd
  const marketCap      = currentPrice?.usd_market_cap
  const change24h      = currentPrice?.usd_24h_change
  const latestSignal   = signalData?.latest_signal
  const distribution   = signalData?.distribution
  const signalHistory  = signalData?.history || []
  const indicatorSeries = indicatorData?.series || []
  const totalSignals   = signalHistory.length

  function fmt(n, decimals = 0) {
    if (n == null) return '—'
    return n.toLocaleString('en-US', { maximumFractionDigits: decimals })
  }

  return (
    <main className="max-w-screen-xl mx-auto px-6 py-8 space-y-6 bg-grid min-h-screen">

      {/* ── Page header ── */}
      <div className="flex items-center justify-between animate-fade-in">
        <div>
          <h1 className="text-2xl font-bold text-white">
            {coin?.label ?? coinId}
            <span className="text-slate-500 font-normal text-base ml-2">/ USD</span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}` : 'Loading…'}
          </p>
        </div>

        {/* Refresh button */}
        <button
          id="refresh-btn"
          onClick={loadData}
          disabled={loading}
          className={clsx(
            'flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold border transition-all duration-200',
            'border-white/[0.08] text-slate-400 hover:text-white hover:border-brand/50 hover:bg-brand/10',
            loading && 'opacity-50 cursor-not-allowed'
          )}
        >
          <RefreshCw className={clsx('w-4 h-4', loading && 'animate-spin')} />
          Refresh
        </button>
      </div>

      {/* ── Error banner ── */}
      {error && (
        <div className="flex items-center gap-3 p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm animate-fade-in">
          <AlertTriangle className="w-5 h-5 flex-shrink-0" />
          <div>
            <p className="font-semibold">Data fetch failed</p>
            <p className="text-xs text-red-400/80 mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {/* ── Stats row ── */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          label="Current Price"
          value={usdPrice != null ? `$${fmt(usdPrice)}` : '—'}
          icon={DollarSign}
          color="text-brand-light"
          loading={loading}
        />
        <StatTile
          label="24h Change"
          value={change24h != null ? `${change24h >= 0 ? '+' : ''}${change24h.toFixed(2)}%` : '—'}
          icon={change24h >= 0 ? TrendingUp : TrendingDown}
          color={change24h >= 0 ? 'text-emerald-400' : 'text-red-400'}
          loading={loading}
        />
        <StatTile
          label="Market Cap"
          value={marketCap != null ? `$${(marketCap / 1e9).toFixed(2)}B` : '—'}
          icon={BarChart2}
          color="text-slate-200"
          loading={loading}
        />
        <StatTile
          label="Data Points"
          value={indicatorSeries.length > 0 ? fmt(indicatorSeries.length) : '—'}
          sub={`${days}d window`}
          icon={TrendingUp}
          color="text-slate-200"
          loading={loading}
        />
      </div>

      {/* ── Signal card + Distribution ── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2">
          <SignalCard
            signal={latestSignal}
            currentPrice={currentPrice}
            coin={coin}
            currency="usd"
            loading={loading}
          />
        </div>
        <div>
          <DistributionBar distribution={distribution} total={totalSignals} />
        </div>
      </div>

      {/* ── Chart panel ── */}
      <Chart
        indicatorSeries={indicatorSeries}
        signalHistory={signalHistory}
        loading={loading}
      />

      {/* ── Signal history table ── */}
      <HistoryTable history={signalHistory} loading={loading} />

    </main>
  )
}
