# 📈 CryptoTrend AI – Time-Series Signal Detection System

A full-stack application that fetches live cryptocurrency data, computes technical indicators, and generates **BUY / SELL / HOLD** trading signals in real-time.

![Tech Stack](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat&logo=fastapi)
![Tech Stack](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61dafb?style=flat&logo=react)
![Tech Stack](https://img.shields.io/badge/Data-CoinGecko%20API-8DC351?style=flat)
![License](https://img.shields.io/badge/License-MIT-blue?style=flat)

---

## 🚀 Features

- 📡 **Live Data** — Fetches OHLC & price data from CoinGecko (free tier)
- 📊 **Technical Indicators** — SMA, EMA (12/26), RSI (14), MACD (12/26/9)
- 🤖 **Signal Engine** — 7-layer false-positive filtering system (BUY / SELL / HOLD)
- 🎨 **Premium Dashboard** — Dark glassmorphism UI with animated charts
- ⚡ **Caching** — TTL cache prevents CoinGecko rate-limit (429) errors
- 🔌 **REST API** — FastAPI with auto-generated Swagger docs (`/docs`)

---

## 🧱 Tech Stack

| Layer     | Technology          |
|-----------|---------------------|
| Backend   | Python 3.11, FastAPI, Uvicorn |
| HTTP Client | httpx (async)     |
| Validation | Pydantic v2        |
| Frontend  | React 18, Vite, Tailwind CSS |
| Charts    | Recharts           |
| Icons     | Lucide React       |
| Data API  | CoinGecko (free)   |

---

## 📁 Project Structure

```
CryptoTrendAI/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entry point
│   │   ├── routes/crypto.py        # /prices, /indicators, /signals endpoints
│   │   ├── services/
│   │   │   ├── data_fetcher.py     # CoinGecko API + TTL cache
│   │   │   ├── indicators.py       # SMA, EMA, RSI, MACD
│   │   │   └── signal_generator.py # 7-layer BUY/SELL/HOLD engine
│   │   ├── models/schema.py        # Pydantic response models
│   │   └── utils/helpers.py        # Shared utility functions
│   └── requirements.txt
│
└── frontend/
    ├── src/
    │   ├── components/
    │   │   ├── Navbar.jsx          # Top nav with coin/day selectors
    │   │   ├── SignalCard.jsx       # Latest signal with confidence meter
    │   │   └── Chart.jsx           # 3-tab chart (Price / RSI / MACD)
    │   ├── pages/Dashboard.jsx     # Main dashboard page
    │   └── services/api.js         # Axios API client
    └── package.json
```

---

## ⚙️ Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+
- Git

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/CryptoTrendAI.git
cd CryptoTrendAI
```

### 2. Start the Backend
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```
API docs available at: `http://localhost:8000/docs`

### 3. Start the Frontend
```bash
cd frontend
npm install
npm run dev
```
Open: `http://localhost:5173`

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/prices` | OHLC data + live spot price |
| GET | `/api/v1/indicators` | SMA, EMA, RSI, MACD series |
| GET | `/api/v1/signals` | BUY/SELL/HOLD signal history |
| GET | `/docs` | Swagger UI |
| GET | `/` | Health check |

### Query Parameters
| Param | Default | Description |
|-------|---------|-------------|
| `coin_id` | `bitcoin` | CoinGecko coin ID |
| `vs_currency` | `usd` | Quote currency |
| `days` | `30` | Historical window |

---

## 🤖 Signal Logic

Signals require ALL of the following conditions to be met simultaneously:

| Layer | Condition |
|-------|-----------|
| 1 | Multi-bar EMA crossover (2 bars confirmed) |
| 2 | EMA gap ≥ 0.10% (noise filter) |
| 3 | MACD histogram aligned with direction |
| 4 | RSI zone check (< 68 for BUY, > 32 for SELL) |
| 5 | RSI trending in signal direction |
| 6 | 5-candle cooldown (prevents whipsaws) |
| 7 | Confidence score ≥ 40% |

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

> Built with ❤️ using FastAPI + React
