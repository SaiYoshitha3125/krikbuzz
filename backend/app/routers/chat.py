from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_service import ai_service
from app.auth import require_user
from app.database import get_db
from app.models import ChatMessage, Match, User
from app.redis_client import redis_bus
from app.schemas import ChatMessageOut, ChatRequest
from app.ws_manager import ws_manager

router = APIRouter(prefix="/api/matches", tags=["chat"])


@router.get("/{match_id}/chat", response_model=list[ChatMessageOut])
async def get_chat_messages(match_id: str, db: AsyncSession = Depends(get_db)) -> list[ChatMessage]:
    res = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.match_id == match_id, ChatMessage.is_flagged == False)  # noqa: E712
        .order_by(ChatMessage.created_at.desc())
        .limit(60)
    )
    rows = list(res.scalars().all())
    rows.reverse()
    return rows


@router.post("/{match_id}/chat", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
async def post_chat_message(
    match_id: str,
    payload: ChatRequest,
    user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> ChatMessage:
    match_res = await db.execute(select(Match).where(Match.id == match_id))
    if not match_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    # Reaction flow
    if payload.action == "react" and payload.message_id and payload.emoji:
        msg_res = await db.execute(
            select(ChatMessage).where(
                ChatMessage.id == payload.message_id,
                ChatMessage.match_id == match_id,
            )
        )
        msg = msg_res.scalar_one_or_none()
        if not msg:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        reactions = dict(msg.reactions or {})
        reactions[payload.emoji] = int(reactions.get(payload.emoji, 0)) + 1
        msg.reactions = reactions
        await db.commit()
        await db.refresh(msg)
        await ws_manager.broadcast(
            match_id,
            {
                "type": "reaction",
                "data": {"message_id": msg.id, "reactions": msg.reactions},
            },
        )
        return msg

    # Rate limit: 5 messages per 10 seconds per user
    allowed = await redis_bus.check_rate_limit(f"chat:rl:{user.id}", limit=5, window_seconds=10)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a few seconds before sending another message.",
        )

    is_flagged, reason = await ai_service.moderate_chat(payload.message)
    if is_flagged:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Message blocked by AI moderation: {reason}",
        )

    msg = ChatMessage(
        match_id=match_id,
        user_id=user.id,
        username=user.username,
        avatar_color=user.avatar_color,
        team_tag=(payload.team_tag or user.favorite_team or "IND").upper(),
        message=payload.message.strip(),
        reactions={},
        is_flagged=False,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    await ws_manager.broadcast(
        match_id,
        {
            "type": "chat",
            "data": {
                "id": msg.id,
                "match_id": msg.match_id,
                "user_id": msg.user_id,
                "username": msg.username,
                "avatar_color": msg.avatar_color,
                "team_tag": msg.team_tag,
                "message": msg.message,
                "reactions": msg.reactions,
                "is_flagged": msg.is_flagged,
                "created_at": msg.created_at.isoformat(),
            },
        },
    )
    return msg
