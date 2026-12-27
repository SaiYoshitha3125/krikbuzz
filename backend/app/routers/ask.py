from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_service import ai_service
from app.database import get_db
from app.models import Ball
from app.redis_client import redis_bus
from app.schemas import AskRequest, AskResponse
from app.scoring import compute_match_snapshot

router = APIRouter(prefix="/api/matches", tags=["ai"])


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_the_match(
    match_id: str,
    payload: AskRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AskResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not await redis_bus.check_rate_limit(f"ai:ask:{client_ip}", limit=15, window_seconds=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many AI questions. Please wait a minute.",
        )
    online = await redis_bus.get_online(match_id)
    snapshot = await compute_match_snapshot(db, match_id, online_fans=max(1, online))
    if not snapshot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    hl_res = await db.execute(
        select(Ball)
        .where(
            Ball.match_id == match_id,
            (Ball.is_wicket == True) | (Ball.is_six == True) | (Ball.is_four == True),  # noqa: E712
        )
        .order_by(Ball.seq.desc())
        .limit(6)
    )
    highlights = [
        f"Ov {b.overs_display}: {b.ai_commentary or b.commentary}"
        for b in hl_res.scalars().all()
    ]

    answer, provider = await ai_service.answer_match_question(
        payload.question, snapshot, highlights
    )
    batsmen = snapshot.get("batsmen", [])
    bowlers = snapshot.get("bowlers", [])
    top_scorer = max(batsmen, key=lambda x: x["runs"], default=None)
    top_bowler = max(bowlers, key=lambda x: (x["wickets"], -x["economy"]), default=None)

    return AskResponse(
        answer=answer,
        grounded_facts={
            "current_innings": snapshot["current_innings"],
            "partnership": snapshot["partnership"],
            "top_scorer": top_scorer,
            "top_bowler": top_bowler,
            "highlights": highlights[:3],
        },
        provider=provider,
    )
