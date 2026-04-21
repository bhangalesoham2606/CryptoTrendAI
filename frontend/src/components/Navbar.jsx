/**
 * Navbar – Top navigation bar
 * Features: Logo, live clock, coin selector, days selector
 */

import { useState, useEffect } from 'react'
import { TrendingUp, Clock, ChevronDown } from 'lucide-react'
import { SUPPORTED_COINS, SUPPORTED_DAYS } from '../services/api'
import clsx from 'clsx'

export default function Navbar({ coinId, setCoinId, days, setDays, loading }) {
  const [time, setTime] = useState(new Date())

  // Live clock — updates every second
  useEffect(() => {
    const timer = setInterval(() => setTime(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])

  const selectedCoin = SUPPORTED_COINS.find(c => c.id === coinId)

  return (
    <nav className="sticky top-0 z-50 w-full border-b border-white/[0.06] backdrop-blur-xl bg-navy-900/80">
      <div className="max-w-screen-xl mx-auto px-6 h-16 flex items-center justify-between gap-6">

        {/* ── Logo ── */}
        <div className="flex items-center gap-3 flex-shrink-0">
          <div className="w-9 h-9 rounded-xl bg-brand/20 border border-brand/30 flex items-center justify-center shadow-glow-brand">
            <TrendingUp className="w-5 h-5 text-brand-light" />
          </div>
          <div className="hidden sm:block">
            <span className="text-base font-bold gradient-text">CryptoTrend AI</span>
            <p className="text-[10px] text-slate-500 leading-none mt-0.5">Signal Detection System</p>
          </div>
        </div>

        {/* ── Controls ── */}
        <div className="flex items-center gap-3">

          {/* Coin selector */}
          <div className="relative">
            <select
              id="coin-selector"
              value={coinId}
              onChange={e => setCoinId(e.target.value)}
              disabled={loading}
              className={clsx(
                'input-select pr-8 appearance-none min-w-[130px]',
                loading && 'opacity-50 cursor-not-allowed'
              )}
            >
              {SUPPORTED_COINS.map(coin => (
                <option key={coin.id} value={coin.id}>
                  {coin.symbol} — {coin.label}
                </option>
              ))}
            </select>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>

          {/* Days selector */}
          <div className="relative">
            <select
              id="days-selector"
              value={days}
              onChange={e => setDays(Number(e.target.value))}
              disabled={loading}
              className={clsx(
                'input-select pr-8 appearance-none min-w-[90px]',
                loading && 'opacity-50 cursor-not-allowed'
              )}
            >
              {SUPPORTED_DAYS.map(d => (
                <option key={d} value={d}>{d}D</option>
              ))}
            </select>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>

          {/* Live clock */}
          <div className="hidden md:flex items-center gap-2 px-3 py-2 rounded-xl bg-navy-800/60 border border-white/[0.06] text-xs font-mono text-slate-400">
            <Clock className="w-3.5 h-3.5" />
            <span>{time.toUTCString().slice(17, 25)} UTC</span>
          </div>

          {/* Loading indicator dot */}
          {loading && (
            <span className="relative flex h-2.5 w-2.5">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand opacity-75" />
              <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-brand" />
            </span>
          )}
        </div>
      </div>
    </nav>
  )
}
