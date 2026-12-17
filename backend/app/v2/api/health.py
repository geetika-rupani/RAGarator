"""V2 health check: reports whether the app and its database are reachable."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.v2 import V2_VERSION
from app.v2.core.logging import get_logger
from app.v2.db.session import get_db

router = APIRouter()
log = get_logger("api.health")


@router.get("/health")
def health(db: Session = Depends(get_db)) -> JSONResponse:
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError as exc:
        log.warning("database health check failed", extra={"error": str(exc)})
        database = "unavailable"
    ok = database == "ok"
    return JSONResponse(
        status_code=200 if ok else 503,
        content={
            "status": "ok" if ok else "degraded",
            "version": V2_VERSION,
            "database": database,
        },
    )
