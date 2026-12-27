import asyncio
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.live_feed import live_feed
from app.redis_client import redis_bus
from app.routers import ask, auth, chat, health, matches, predictions
from app.simulator import seed_demo_data, simulate_next_ball
from app.ws_manager import ws_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("krikbuzz.main")
settings = get_settings()
INSTANCE_ID = str(uuid.uuid4())


async def _demo_ticker() -> None:
    logger.info("Starting continuous demo match ticker (interval=%.1fs, instance=%s)", settings.demo_tick_seconds, INSTANCE_ID[:8])
    while True:
        try:
            await asyncio.sleep(settings.demo_tick_seconds)
            is_leader = await redis_bus.acquire_leader_lock("demo_ticker", INSTANCE_ID, ttl_seconds=15)
            if is_leader:
                await simulate_next_ball("demo", outcome="auto")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Demo ticker iteration error: %s", exc)


async def _live_feed_poller() -> None:
    logger.info("Starting live cricket API poller (interval=%.1fs, instance=%s)", settings.live_feed_poll_seconds, INSTANCE_ID[:8])
    while True:
        try:
            is_leader = await redis_bus.acquire_leader_lock("live_feed_poller", INSTANCE_ID, ttl_seconds=30)
            if is_leader:
                await live_feed.poll_once()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Live feed poll error: %s", exc)
        await asyncio.sleep(settings.live_feed_poll_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production()
    await init_db()
    await redis_bus.connect()
    await redis_bus.start_listener()
    await seed_demo_data()
    ticker_task = asyncio.create_task(_demo_ticker())
    feed_task = asyncio.create_task(_live_feed_poller()) if live_feed.is_enabled else None
    try:
        yield
    finally:
        ticker_task.cancel()
        if feed_task:
            feed_task.cancel()
        try:
            await ticker_task
        except asyncio.CancelledError:
            pass
        if feed_task:
            try:
                await feed_task
            except asyncio.CancelledError:
                pass
        await redis_bus.release_leader_lock("demo_ticker", INSTANCE_ID)
        await redis_bus.release_leader_lock("live_feed_poller", INSTANCE_ID)
        await redis_bus.close()


is_prod = settings.environment.lower() == "production"
app = FastAPI(
    title="Krikbuzz Live API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None if is_prod else "/docs",
    redoc_url=None if is_prod else "/redoc",
    openapi_url=None if is_prod else "/openapi.json",
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if is_prod:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
has_wildcard = not origins or "*" in origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if has_wildcard else origins,
    allow_credentials=not has_wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(matches.router)
app.include_router(predictions.router)
app.include_router(chat.router)
app.include_router(ask.router)


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    matchId: str = Query(default="demo"),
    since: int = Query(default=0, ge=0),
) -> None:
    await ws_manager.handle_connection(websocket, match_id=matchId, since=since)
