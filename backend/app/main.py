"""
CryptoTrend AI – Main Application Entry Point
----------------------------------------------
Initializes the FastAPI app, configures CORS middleware,
and registers all route modules.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Import the crypto router (will be created in routes/crypto.py)
from app.routes import crypto

# ---------------------------------------------------------------------------
# App Initialization
# ---------------------------------------------------------------------------

app = FastAPI(
    title="CryptoTrend AI",
    description="Time-Series Signal Detection System for Cryptocurrency Markets",
    version="1.0.0",
    docs_url="/docs",       # Swagger UI
    redoc_url="/redoc",     # ReDoc UI
)

# ---------------------------------------------------------------------------
# CORS Middleware
# Allow the React frontend (running on localhost:5173) to communicate
# with this backend during development.
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite dev server (React)
        "http://localhost:3000",   # Alternative dev port
    ],
    allow_credentials=True,
    allow_methods=["*"],           # Allow all HTTP methods
    allow_headers=["*"],           # Allow all headers
)

# ---------------------------------------------------------------------------
# Router Registration
# Each domain (crypto, etc.) has its own router for clean separation.
# ---------------------------------------------------------------------------

app.include_router(
    crypto.router,
    prefix="/api/v1",              # All crypto routes → /api/v1/...
    tags=["Crypto"],
)

# ---------------------------------------------------------------------------
# Health Check Endpoint
# Useful for monitoring and deployment readiness checks.
# ---------------------------------------------------------------------------

@app.get("/", tags=["Health"])
def health_check():
    """
    Root endpoint – confirms the API is live.
    Returns service name and current API version.
    """
    return {
        "service": "CryptoTrend AI",
        "version": "1.0.0",
        "status": "operational",
    }
