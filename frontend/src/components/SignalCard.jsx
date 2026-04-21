/**
 * SignalCard – Displays the latest trading signal with confidence meter,
 * price info, and human-readable reasoning.
 */

import { TrendingUp, TrendingDown, Minus, ShieldCheck, AlertCircle } from 'lucide-react'
import clsx from 'clsx'

// ---------------------------------------------------------------------------
// Signal metadata map – colours, icons, labels per signal type
// ---------------------------------------------------------------------------

const SIGNAL_META = {
  BUY: {
    label:      'BUY',
    icon:       TrendingUp,
    textClass:  'text-emerald-400',
    glowClass:  'shadow-glow-buy',
    borderClass:'border-emerald-500/30',
    bgClass:    'bg-emerald-500/10',
    barClass:   'bg-emerald-500',
    badgeClass: 'badge-buy',
    dot:        'bg-emerald-400',
  },
  SELL: {
    label:      'SELL',
    icon:       TrendingDown,
    textClass:  'text-red-400',
    glowClass:  'shadow-glow-sell',
    borderClass:'border-red-500/30',
    bgClass:    'bg-red-500/10',
    barClass:   'bg-red-500',
    badgeClass: 'badge-sell',
    dot:        'bg-red-400',
  },
  HOLD: {
    label:      'HOLD',
    icon:       Minus,
    textClass:  'text-amber-400',
    glowClass:  'shadow-glow-hold',
    borderClass:'border-amber-500/30',
    bgClass:    'bg-amber-500/10',
    barClass:   'bg-amber-500',
    badgeClass: 'badge-hold',
    dot:        'bg-amber-400',
  },
}

// ---------------------------------------------------------------------------
// Confidence colour based on score
// ---------------------------------------------------------------------------

function confidenceColor(score) {
  if (score >= 70) return 'text-emerald-400'
  if (score >= 45) return 'text-amber-400'
  return 'text-slate-400'
}

// ---------------------------------------------------------------------------
// Format price with commas and 2 decimal places
// ---------------------------------------------------------------------------

function formatPrice(value, currency = 'usd') {
  if (value == null) return '—'
  return new Intl.NumberFormat('en-US', {
    style:                 'currency',
    currency:              currency.toUpperCase(),
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value)
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function SignalCard({ signal, currentPrice, coin, currency = 'usd', loading }) {

  if (loading) {
    return (
      <div className="glass-card p-6 animate-fade-in">
        <div className="skeleton h-4 w-32 mb-4" />
        <div className="skeleton h-14 w-40 mb-4" />
        <div className="skeleton h-3 w-full mb-2" />
        <div className="skeleton h-3 w-3/4" />
      </div>
    )
  }

  if (!signal) {
    return (
      <div className="glass-card p-6 flex items-center gap-3 text-slate-500">
        <AlertCircle className="w-5 h-5 flex-shrink-0" />
        <p className="text-sm">No signal data available. Try selecting a coin.</p>
      </div>
    )
  }

  const type = signal.signal || 'HOLD'
  const meta = SIGNAL_META[type] || SIGNAL_META.HOLD
  const Icon = meta.icon
  const confidence = signal.confidence ?? 0
  const price24hChange = currentPrice?.usd_24h_change

  return (
    <div className={clsx(
      'glass-card p-6 border animate-slide-up transition-all duration-300',
      meta.borderClass,
      meta.glowClass,
    )}>

      {/* Header row */}
      <div className="flex items-center justify-between mb-5">
        <div className="flex items-center gap-2.5">
          {/* Live pulse dot */}
          <span className="relative flex h-2.5 w-2.5">
            <span className={clsx('animate-ping absolute inline-flex h-full w-full rounded-full opacity-60', meta.dot)} />
            <span className={clsx('relative inline-flex rounded-full h-2.5 w-2.5', meta.dot)} />
          </span>
          <span className="text-xs font-semibold uppercase tracking-widest text-slate-400">
            Latest Signal
          </span>
        </div>
        <ShieldCheck className="w-4 h-4 text-slate-500" />
      </div>

      {/* Signal type + icon */}
      <div className={clsx(
        'flex items-center gap-4 mb-5 p-4 rounded-xl',
        meta.bgClass,
      )}>
        <div className={clsx('p-2.5 rounded-xl', meta.bgClass, 'border', meta.borderClass)}>
          <Icon className={clsx('w-8 h-8', meta.textClass)} strokeWidth={2.5} />
        </div>
        <div>
          <p className={clsx('text-4xl font-extrabold tracking-tight', meta.textClass)}>
            {type}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {signal.timestamp
              ? new Date(signal.timestamp).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
              : 'N/A'}
          </p>
        </div>
      </div>

      {/* Price row */}
      <div className="flex items-end justify-between mb-5">
        <div>
          <p className="stat-label mb-1">Price at Signal</p>
          <p className="stat-value text-white">
            {formatPrice(signal.price, currency)}
          </p>
        </div>

        {/* 24h change */}
        {price24hChange != null && (
          <div className={clsx(
            'text-sm font-semibold px-3 py-1.5 rounded-lg',
            price24hChange >= 0
              ? 'text-emerald-400 bg-emerald-500/10'
              : 'text-red-400 bg-red-500/10'
          )}>
            {price24hChange >= 0 ? '+' : ''}{price24hChange.toFixed(2)}%
            <span className="text-xs font-normal ml-1 opacity-70">24h</span>
          </div>
        )}
      </div>

      {/* Confidence meter */}
      <div className="mb-5">
        <div className="flex items-center justify-between mb-2">
          <span className="stat-label">Confidence</span>
          <span className={clsx('text-sm font-bold font-mono', confidenceColor(confidence))}>
            {confidence}%
          </span>
        </div>
        <div className="h-2 w-full bg-white/[0.05] rounded-full overflow-hidden">
          <div
            className={clsx('h-full rounded-full confidence-bar', meta.barClass)}
            style={{ width: `${confidence}%` }}
          />
        </div>
      </div>

      {/* Reason text */}
      <div className="rounded-xl bg-white/[0.03] border border-white/[0.06] p-3.5">
        <p className="text-xs text-slate-400 leading-relaxed">
          {signal.reason || 'No reason provided.'}
        </p>
      </div>
    </div>
  )
}
