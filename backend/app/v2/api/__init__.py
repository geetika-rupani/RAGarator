"""V2 HTTP layer. `router` is mounted at /api/v2 by app.main."""

from fastapi import APIRouter

from app.v2.api.health import router as health_router

router = APIRouter()
router.include_router(health_router, tags=["v2"])
