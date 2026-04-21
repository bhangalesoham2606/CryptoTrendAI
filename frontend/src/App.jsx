/**
 * App – Root component
 * Manages global state: selected coin and days window.
 * Passes state + setters to Navbar and Dashboard.
 */

import { useState } from 'react'
import Navbar    from './components/Navbar'
import Dashboard from './pages/Dashboard'

export default function App() {
  const [coinId,  setCoinId]  = useState('bitcoin')
  const [days,    setDays]    = useState(60)
  const [loading, setLoading] = useState(false)

  return (
    <div className="min-h-screen bg-navy-950">
      <Navbar
        coinId={coinId}    setCoinId={setCoinId}
        days={days}        setDays={setDays}
        loading={loading}
      />
      <Dashboard
        coinId={coinId}
        days={days}
        onLoadingChange={setLoading}
      />
    </div>
  )
}
