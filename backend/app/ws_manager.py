import asyncio
import json
import logging
from typing import Any
from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models import Ball
from app.redis_client import redis_bus

logger = logging.getLogger("krikbuzz.ws")


def ball_to_dict(b: Ball) -> dict[str, Any]:
    return {
        "id": b.id,
        "match_id": b.match_id,
        "innings_number": b.innings_number,
        "seq": b.seq,
        "over_number": b.over_number,
        "ball_in_over": b.ball_in_over,
        "legal_ball_number": b.legal_ball_number,
        "batsman": b.batsman,
        "non_striker": b.non_striker,
        "bowler": b.bowler,
        "runs_batter": b.runs_batter,
        "runs_extras": b.runs_extras,
        "extra_type": b.extra_type,
        "is_wicket": b.is_wicket,
        "wicket_kind": b.wicket_kind,
        "dismissed_player": b.dismissed_player,
        "is_four": b.is_four,
        "is_six": b.is_six,
        "is_legal": b.is_legal,
        "commentary": b.commentary,
        "ai_commentary": b.ai_commentary,
        "total_runs": b.total_runs,
        "total_wickets": b.total_wickets,
        "overs_display": b.overs_display,
        "created_at": b.created_at.isoformat() if b.created_at else None,
    }


class WebSocketManager:
    """Manages WebSocket connections with race-free replay + live Redis pub/sub streaming."""

    def channel_for(self, match_id: str) -> str:
        return f"match:{match_id}:events"

    async def broadcast(self, match_id: str, event: dict[str, Any]) -> None:
        await redis_bus.publish(self.channel_for(match_id), event)

    async def handle_connection(
        self,
        websocket: WebSocket,
        match_id: str,
        since: int = 0,
    ) -> None:
        await websocket.accept()
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=512)
        channel = self.channel_for(match_id)

        async def _enqueue(payload: dict[str, Any]) -> None:
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            await queue.put(payload)

        # Subscribe BEFORE querying DB so no ball published during the query is missed
        redis_bus.subscribe_local(channel, _enqueue)
        online_count = await redis_bus.incr_online(match_id)
        await self.broadcast(match_id, {"type": "online_count", "data": {"online_fans": online_count}})

        last_sent_seq = since
        try:
            async with AsyncSessionLocal() as db:
                res = await db.execute(
                    select(Ball)
                    .where(Ball.match_id == match_id, Ball.seq > since)
                    .order_by(Ball.seq.asc())
                )
                missed_balls = list(res.scalars().all())

            for ball in missed_balls:
                await websocket.send_text(
                    json.dumps({"type": "ball", "data": ball_to_dict(ball)})
                )
                last_sent_seq = max(last_sent_seq, ball.seq)

            await websocket.send_text(
                json.dumps(
                    {
                        "type": "sync_complete",
                        "data": {"last_seq": last_sent_seq, "online_fans": online_count},
                    }
                )
            )

            async def _reader() -> None:
                try:
                    while True:
                        msg = await websocket.receive_text()
                        if msg == "ping":
                            await websocket.send_text(json.dumps({"type": "pong"}))
                except WebSocketDisconnect:
                    pass
                except Exception:
                    pass

            reader_task = asyncio.create_task(_reader())
            try:
                while not reader_task.done():
                    try:
                        event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    except asyncio.TimeoutError:
                        await websocket.send_text(json.dumps({"type": "heartbeat"}))
                        continue

                    if event.get("type") == "ball":
                        seq = int(event["data"]["seq"])
                        if seq <= last_sent_seq:
                            continue
                        last_sent_seq = seq

                    await websocket.send_text(json.dumps(event, default=str))
            finally:
                reader_task.cancel()
                try:
                    await reader_task
                except asyncio.CancelledError:
                    pass

        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.debug("WebSocket closed for %s: %s", match_id, exc)
        finally:
            redis_bus.unsubscribe_local(channel, _enqueue)
            remaining = await redis_bus.decr_online(match_id)
            await self.broadcast(match_id, {"type": "online_count", "data": {"online_fans": remaining}})


ws_manager = WebSocketManager()
