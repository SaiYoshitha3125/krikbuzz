from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_service import ai_service
from app.database import get_db
from app.live_feed import live_feed
from app.redis_client import redis_bus

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    redis_ok = not redis_bus.use_memory
    feed_health = live_feed.get_feed_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "redis": "connected" if redis_ok else "in-memory-fallback",
        "ai_provider": ai_service.active_provider(),
        "live_feed": feed_health["status"],
        "live_feed_health": feed_health,
    }
