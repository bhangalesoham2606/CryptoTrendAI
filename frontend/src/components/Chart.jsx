/**
 * Chart – Interactive multi-panel price chart with indicator overlays.
 * Uses Recharts (ComposedChart) for:
 *   Panel 1 → Price + SMA + EMA short/long + BUY/SELL markers
 *   Panel 2 → RSI with overbought/oversold bands
 *   Panel 3 → MACD line + signal + histogram
 */

import { useMemo, useState } from 'react'
import {
  ComposedChart, LineChart, BarChart,
  Line, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ReferenceLine, ResponsiveContainer,
  Area, AreaChart,
} from 'recharts'
import { BarChart2, Activity, TrendingUp } from 'lucide-react'
import clsx from 'clsx'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function fmtDate(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

function fmtPrice(v) {
  if (v == null) return ''
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(v)
}

// Custom recharts tooltip
function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-navy-900/95 border border-white/10 rounded-xl px-4 py-3 text-xs shadow-xl min-w-[180px]">
      <p className="text-slate-400 mb-2 font-medium">{fmtDate(label)}</p>
      {payload.map((entry) => (
        entry.value != null && (
          <div key={entry.dataKey} className="flex items-center justify-between gap-6 mb-1">
            <span style={{ color: entry.color }} className="font-medium">{entry.name}</span>
            <span className="font-mono text-slate-200">
              {typeof entry.value === 'number' ? entry.value.toFixed(2) : entry.value}
            </span>
          </div>
        )
      ))}
    </div>
  )
}

// Signal scatter markers rendered as custom dots on the price line
function SignalDot({ cx, cy, payload }) {
  if (!payload?.signal || payload.signal === 'HOLD') return null
  const isBuy = payload.signal === 'BUY'
  return (
    <g>
      <circle
        cx={cx} cy={cy} r={6}
        fill={isBuy ? '#10b981' : '#ef4444'}
        stroke={isBuy ? '#34d399' : '#f87171'}
        strokeWidth={2}
        opacity={0.9}
      />
      <text x={cx} y={cy - 12} textAnchor="middle" fontSize={9} fill={isBuy ? '#34d399' : '#f87171'} fontWeight="bold">
        {isBuy ? '▲' : '▼'}
      </text>
    </g>
  )
}

// ---------------------------------------------------------------------------
// Tabs
// ---------------------------------------------------------------------------

const TABS = [
  { id: 'price', label: 'Price & EMA', icon: TrendingUp },
  { id: 'rsi',   label: 'RSI',         icon: Activity   },
  { id: 'macd',  label: 'MACD',        icon: BarChart2  },
]

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function Chart({ indicatorSeries, signalHistory, loading }) {

  const [activeTab, setActiveTab] = useState('price')

  // Merge indicator series with signal data for unified chart data
  const chartData = useMemo(() => {
    if (!indicatorSeries?.length) return []
    const signalMap = {}
    if (signalHistory?.length) {
      signalHistory.forEach(s => { signalMap[s.timestamp] = s.signal })
    }
    return indicatorSeries.map(point => ({
      ...point,
      signal: signalMap[point.timestamp] || null,
    }))
  }, [indicatorSeries, signalHistory])

  // ── Loading skeleton ──
  if (loading) {
    return (
      <div className="glass-card p-6 animate-fade-in">
        <div className="skeleton h-4 w-40 mb-6" />
        <div className="skeleton w-full" style={{ height: 320 }} />
      </div>
    )
  }

  if (!chartData.length) {
    return (
      <div className="glass-card p-6 flex items-center justify-center h-80 text-slate-500 text-sm">
        No chart data yet. Select a coin to load.
      </div>
    )
  }

  // Shared axis & grid props
  const axisStyle  = { fill: '#64748b', fontSize: 11, fontFamily: 'JetBrains Mono, monospace' }
  const gridStyle  = { stroke: 'rgba(255,255,255,0.04)', strokeDasharray: '3 3' }
  const chartProps = {
    data: chartData,
    margin: { top: 10, right: 10, left: 0, bottom: 0 },
  }

  return (
    <div className="glass-card p-6 animate-slide-up">

      {/* Tab bar */}
      <div className="flex items-center gap-1 mb-6 bg-navy-900/60 rounded-xl p-1 w-fit border border-white/[0.06]">
        {TABS.map(tab => {
          const Icon = tab.icon
          return (
            <button
              key={tab.id}
              id={`tab-${tab.id}`}
              onClick={() => setActiveTab(tab.id)}
              className={clsx(
                'flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold transition-all duration-200',
                activeTab === tab.id
                  ? 'bg-brand text-white shadow-glow-brand'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-white/[0.04]'
              )}
            >
              <Icon className="w-3.5 h-3.5" />
              {tab.label}
            </button>
          )
        })}
      </div>

      {/* ── Panel: Price + EMA ── */}
      {activeTab === 'price' && (
        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart {...chartProps}>
            <CartesianGrid {...gridStyle} />
            <XAxis dataKey="timestamp" tickFormatter={fmtDate} tick={axisStyle} tickLine={false} axisLine={false} />
            <YAxis tickFormatter={v => fmtPrice(v)} tick={axisStyle} tickLine={false} axisLine={false} width={75} />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8', paddingTop: 12 }} />

            {/* Price area */}
            <Area
              type="monotone"
              dataKey="price"
              name="Price"
              stroke="#6366f1"
              fill="url(#priceGrad)"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: '#818cf8' }}
            />

            {/* SMA */}
            <Line type="monotone" dataKey="sma"       name="SMA(20)"   stroke="#f59e0b" strokeWidth={1.5} dot={false} strokeDasharray="4 3" />
            {/* EMA Short */}
            <Line type="monotone" dataKey="ema_short" name="EMA(12)"   stroke="#34d399" strokeWidth={1.5} dot={false} />
            {/* EMA Long */}
            <Line type="monotone" dataKey="ema_long"  name="EMA(26)"   stroke="#f87171" strokeWidth={1.5} dot={false} />

            {/* Signal dots */}
            <Line type="monotone" dataKey="price" name="" stroke="none" dot={<SignalDot />} activeDot={false} legendType="none" />

            {/* Gradient fill */}
            <defs>
              <linearGradient id="priceGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%"  stopColor="#6366f1" stopOpacity={0.15} />
                <stop offset="95%" stopColor="#6366f1" stopOpacity={0}    />
              </linearGradient>
            </defs>
          </ComposedChart>
        </ResponsiveContainer>
      )}

      {/* ── Panel: RSI ── */}
      {activeTab === 'rsi' && (
        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart {...chartProps}>
            <CartesianGrid {...gridStyle} />
            <XAxis dataKey="timestamp" tickFormatter={fmtDate} tick={axisStyle} tickLine={false} axisLine={false} />
            <YAxis domain={[0, 100]} tick={axisStyle} tickLine={false} axisLine={false} width={40} />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8', paddingTop: 12 }} />

            {/* Overbought / Oversold bands */}
            <ReferenceLine y={70} stroke="#ef4444" strokeDasharray="4 3" strokeOpacity={0.6} label={{ value: 'OB 70', fill: '#f87171', fontSize: 10, position: 'right' }} />
            <ReferenceLine y={30} stroke="#10b981" strokeDasharray="4 3" strokeOpacity={0.6} label={{ value: 'OS 30', fill: '#34d399', fontSize: 10, position: 'right' }} />
            <ReferenceLine y={50} stroke="#94a3b8" strokeDasharray="2 4" strokeOpacity={0.3} />

            <Area
              type="monotone"
              dataKey="rsi"
              name="RSI(14)"
              stroke="#a78bfa"
              fill="url(#rsiGrad)"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: '#a78bfa' }}
            />

            <defs>
              <linearGradient id="rsiGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%"  stopColor="#a78bfa" stopOpacity={0.2} />
                <stop offset="95%" stopColor="#a78bfa" stopOpacity={0}   />
              </linearGradient>
            </defs>
          </ComposedChart>
        </ResponsiveContainer>
      )}

      {/* ── Panel: MACD ── */}
      {activeTab === 'macd' && (
        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart {...chartProps}>
            <CartesianGrid {...gridStyle} />
            <XAxis dataKey="timestamp" tickFormatter={fmtDate} tick={axisStyle} tickLine={false} axisLine={false} />
            <YAxis tick={axisStyle} tickLine={false} axisLine={false} width={55} />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8', paddingTop: 12 }} />
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.15)" />

            {/* Histogram bars */}
            <Bar
              dataKey="macd_histogram"
              name="Histogram"
              fill="#6366f1"
              opacity={0.6}
              radius={[2, 2, 0, 0]}
              // Colour each bar green (positive) or red (negative)
              isAnimationActive={true}
            />

            {/* MACD line + Signal line */}
            <Line type="monotone" dataKey="macd"        name="MACD"   stroke="#818cf8" strokeWidth={2}   dot={false} />
            <Line type="monotone" dataKey="macd_signal" name="Signal" stroke="#f59e0b" strokeWidth={1.5} dot={false} strokeDasharray="4 3" />
          </ComposedChart>
        </ResponsiveContainer>
      )}
    </div>
  )
}
