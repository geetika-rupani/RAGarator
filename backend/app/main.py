"""FastAPI entrypoint for RAGarator."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.analyze import router as analyze_router
from app.api.health import router as health_router
from app.api.upload import router as upload_router
from app.config import settings
from app.v2.api import router as v2_router
from app.v2.api.middleware import RequestContextMiddleware
from app.v2.core.logging import configure_logging
from app.v2.core.settings import get_settings as get_v2_settings

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered RAG chunking benchmark: upload a document, compare four "
        "chunking strategies, and receive an explainable recommendation."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api", tags=["health"])
app.include_router(upload_router, prefix="/api", tags=["upload"])
app.include_router(analyze_router, prefix="/api", tags=["analyze"])

# --- V2 (evaluation platform). V1 routes above are unchanged. ---
_v2_settings = get_v2_settings()
configure_logging(_v2_settings.log_level, as_json=_v2_settings.log_json)
app.add_middleware(RequestContextMiddleware)
app.include_router(v2_router, prefix="/api/v2")


@app.get("/")
def root() -> dict:
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }
