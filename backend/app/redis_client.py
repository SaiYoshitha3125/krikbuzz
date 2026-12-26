import asyncio
import json
import logging
import time
from collections import defaultdict
from typing import Any, Awaitable, Callable

import redis.asyncio as aioredis
from app.config import get_settings

logger = logging.getLogger("krikbuzz.redis")
settings = get_settings()


class RedisBus:
    """Async Redis wrapper with pub/sub, rate limiting, and in-memory fallback for local tests."""

    def __init__(self) -> None:
        self.client: aioredis.Redis | None = None
        self.use_memory = False
        self._memory_rates: dict[str, list[float]] = defaultdict(list)
        self._memory_online: dict[str, int] = defaultdict(int)
        self._local_subscribers: dict[str, set[Callable[[dict[str, Any]], Awaitable[None]]]] = defaultdict(set)
        self._pubsub_task: asyncio.Task | None = None

    async def connect(self) -> None:
        try:
            client = aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=2.0,
            )
            await client.ping()
            self.client = client
            self.use_memory = False
            logger.info("Connected to Redis at %s", settings.redis_url)
        except Exception as exc:
            self.client = None
            self.use_memory = True
            logger.warning("Redis unavailable (%s); using in-process pub/sub fallback", exc)

    async def close(self) -> None:
        if self._pubsub_task:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
        if self.client:
            await self.client.aclose()

    def subscribe_local(self, channel: str, callback: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        self._local_subscribers[channel].add(callback)

    def unsubscribe_local(self, channel: str, callback: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        self._local_subscribers[channel].discard(callback)

    async def publish(self, channel: str, payload: dict[str, Any]) -> None:
        if self.client and not self.use_memory:
            try:
                await self.client.publish(channel, json.dumps(payload, default=str))
                return
            except Exception as exc:
                logger.warning("Redis publish failed (%s); falling back to local fanout", exc)
        await self._dispatch_local(channel, payload)

    async def _dispatch_local(self, channel: str, payload: dict[str, Any]) -> None:
        callbacks = list(self._local_subscribers.get(channel, ()))
        if callbacks:
            await asyncio.gather(*(cb(payload) for cb in callbacks), return_exceptions=True)

    async def start_listener(self, pattern: str = "match:*:events") -> None:
        if not self.client or self.use_memory:
            return
        if self._pubsub_task and not self._pubsub_task.done():
            return

        async def _listen() -> None:
            while True:
                try:
                    pubsub = self.client.pubsub()
                    await pubsub.psubscribe(pattern)
                    async for message in pubsub.listen():
                        if message.get("type") == "pmessage":
                            channel = message["channel"]
                            data = json.loads(message["data"])
                            await self._dispatch_local(channel, data)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning("Redis pub/sub listener error (%s), retrying in 1s", exc)
                    await asyncio.sleep(1.0)

        self._pubsub_task = asyncio.create_task(_listen())

    async def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> bool:
        if self.client and not self.use_memory:
            try:
                count = await self.client.incr(key)
                if count == 1:
                    await self.client.expire(key, window_seconds)
                return count <= limit
            except Exception:
                pass
        now = time.monotonic()
        timestamps = [t for t in self._memory_rates[key] if now - t < window_seconds]
        if len(timestamps) >= limit:
            self._memory_rates[key] = timestamps
            return False
        timestamps.append(now)
        self._memory_rates[key] = timestamps
        return True

    async def incr_online(self, match_id: str) -> int:
        if self.client and not self.use_memory:
            try:
                val = await self.client.incr(f"match:{match_id}:online")
                return max(1, int(val))
            except Exception:
                pass
        self._memory_online[match_id] += 1
        return self._memory_online[match_id]

    async def decr_online(self, match_id: str) -> int:
        if self.client and not self.use_memory:
            try:
                val = await self.client.decr(f"match:{match_id}:online")
                if val < 0:
                    await self.client.set(f"match:{match_id}:online", 0)
                    return 0
                return int(val)
            except Exception:
                pass
        self._memory_online[match_id] = max(0, self._memory_online[match_id] - 1)
        return self._memory_online[match_id]

    async def get_online(self, match_id: str) -> int:
        if self.client and not self.use_memory:
            try:
                val = await self.client.get(f"match:{match_id}:online")
                return max(0, int(val or 0))
            except Exception:
                pass
        return self._memory_online[match_id]


redis_bus = RedisBus()
