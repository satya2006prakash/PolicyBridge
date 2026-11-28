"""
PolicyBridge AI — FastAPI Application Entry Point
"""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.limiter import limiter
from app.db.init_db import init_db
from app.api.v1 import auth, users, documents, analysis, findings, reviews, reports, audit, dashboard, public

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


_db_init_error: str | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    global _db_init_error
    logger.info("PolicyBridge AI starting up...")
    # Ensure storage directories exist
    try:
        os.makedirs(settings.storage_path, exist_ok=True)
        os.makedirs(settings.chroma_db_path, exist_ok=True)
    except Exception as e:
        logger.warning(f"Could not create storage directories: {e}")

    # Initialise database (create tables, seed admin)
    try:
        init_db()
        _db_init_error = None
    except Exception as e:
        # Sanitize any credentials before logging/storing
        msg = str(e)
        if "@" in msg:
            msg = msg.split("@")[-1]
        _db_init_error = f"{type(e).__name__}: {msg}"
        logger.error(f"Database initialisation failed: {_db_init_error}")

    logger.info(f"LLM configured: {settings.llm_configured}")
    if not settings.llm_configured:
        logger.warning(
            "GEMINI_API_KEY not configured. AI analysis features will be unavailable. "
            "Set GEMINI_API_KEY in backend/.env to enable AI analysis."
        )
    yield
    logger.info("PolicyBridge AI shutting down...")


app = FastAPI(
    title="PolicyBridge AI",
    description="Evidence-based policy intelligence for more accessible public services.",
    version="1.0.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Global error handlers
# ---------------------------------------------------------------------------

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Never expose internal errors, stack traces, or secrets to the client."""
    logger.error(f"Unhandled exception on {request.method} {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal error occurred. Please try again or contact your administrator."},
    )

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
API_PREFIX = "/api/v1"

app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(users.router, prefix=API_PREFIX)
app.include_router(documents.router, prefix=API_PREFIX)
app.include_router(analysis.router, prefix=API_PREFIX)
app.include_router(findings.router, prefix=API_PREFIX)
app.include_router(reviews.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
app.include_router(audit.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(public.router, prefix=API_PREFIX)


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "degraded" if _db_init_error else "healthy",
        "app": settings.app_name,
        "version": "1.0.0",
        "llm_configured": settings.llm_configured,
        "db_backend": "sqlite" if settings.is_sqlite else "postgresql",
        "db_error": _db_init_error,
        "environment": settings.app_env,
    }
