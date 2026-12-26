from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import optional_user
from app.database import get_db
from app.models import Ball, Innings, Match, User
from app.redis_client import redis_bus
from app.schemas import BallOut, SimulateRequest
from app.scoring import compute_match_snapshot, compute_required_run_rate, compute_run_rate, format_overs
from app.simulator import simulate_next_ball

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("")
async def list_matches(db: AsyncSession = Depends(get_db)) -> list[dict]:
    res = await db.execute(select(Match).order_by(Match.created_at.desc()))
    matches = list(res.scalars().all())
    out = []
    for m in matches:
        inn_res = await db.execute(
            select(Innings)
            .where(Innings.match_id == m.id)
            .order_by(Innings.innings_number.asc())
        )
        innings_list = list(inn_res.scalars().all())
        innings_out = [
            {
                "innings_number": inn.innings_number,
                "batting_team": inn.batting_team,
                "bowling_team": inn.bowling_team,
                "runs": inn.runs,
                "wickets": inn.wickets,
                "legal_balls": inn.legal_balls,
                "overs_display": format_overs(inn.legal_balls),
                "extras": inn.extras,
                "run_rate": compute_run_rate(inn.runs, inn.legal_balls),
                "required_run_rate": compute_required_run_rate(
                    inn.runs, inn.legal_balls, m.overs_limit, inn.target_runs
                ),
                "target_runs": inn.target_runs,
                "is_completed": inn.is_completed,
            }
            for inn in innings_list
        ]
        out.append(
            {
                "id": m.id,
                "title": m.title,
                "tournament": m.tournament,
                "venue": m.venue,
                "team_a": m.team_a,
                "team_a_short": m.team_a_short,
                "team_b": m.team_b,
                "team_b_short": m.team_b_short,
                "overs_limit": m.overs_limit,
                "status": m.status,
                "current_innings_number": m.current_innings_number,
                "toss_info": m.toss_info,
                "innings": innings_out,
            }
        )
    return out


@router.get("/{match_id}")
async def get_match_snapshot(match_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    online = await redis_bus.get_online(match_id)
    snapshot = await compute_match_snapshot(db, match_id, online_fans=max(1, online))
    if not snapshot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    return snapshot


@router.get("/{match_id}/balls", response_model=list[BallOut])
async def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[Ball]:
    res = await db.execute(
        select(Ball)
        .where(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
    )
    return list(res.scalars().all())


@router.post("/{match_id}/simulate")
async def trigger_simulate(
    match_id: str,
    payload: SimulateRequest | None = None,
    _user: User | None = Depends(optional_user),
) -> dict:
    req = payload or SimulateRequest()
    balls = []
    for _ in range(req.count):
        b = await simulate_next_ball(match_id=match_id, outcome=req.outcome)
        if not b:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
        balls.append(b)
    return {"simulated": len(balls), "balls": balls}
