from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_user
from app.database import get_db
from app.models import Innings, LeaderboardScore, Match, Prediction, PredictionResult, User
from app.redis_client import redis_bus
from app.schemas import LeaderboardEntryOut, PredictionOut, PredictionRequest

router = APIRouter(prefix="/api/matches", tags=["predictions"])


@router.get("/{match_id}/leaderboard", response_model=list[LeaderboardEntryOut])
async def get_leaderboard(match_id: str, db: AsyncSession = Depends(get_db)) -> list[LeaderboardEntryOut]:
    res = await db.execute(
        select(LeaderboardScore)
        .where(LeaderboardScore.match_id == match_id)
        .order_by(
            desc(LeaderboardScore.points),
            desc(LeaderboardScore.correct_predictions),
            desc(LeaderboardScore.current_streak),
        )
        .limit(50)
    )
    rows = list(res.scalars().all())
    return [
        LeaderboardEntryOut(
            rank=idx + 1,
            user_id=row.user_id,
            username=row.username,
            points=row.points,
            correct_predictions=row.correct_predictions,
            total_predictions=row.total_predictions,
            current_streak=row.current_streak,
            best_streak=row.best_streak,
        )
        for idx, row in enumerate(rows)
    ]


@router.get("/{match_id}/predictions", response_model=list[PredictionOut])
async def get_user_predictions(
    match_id: str,
    user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> list[PredictionOut]:
    preds_res = await db.execute(
        select(Prediction)
        .where(Prediction.match_id == match_id, Prediction.user_id == user.id)
        .order_by(Prediction.innings_number.desc(), Prediction.over_number.desc())
    )
    preds = list(preds_res.scalars().all())
    out: list[PredictionOut] = []
    for p in preds:
        r_res = await db.execute(
            select(PredictionResult).where(PredictionResult.prediction_id == p.id)
        )
        r = r_res.scalar_one_or_none()
        out.append(
            PredictionOut(
                id=p.id,
                match_id=p.match_id,
                innings_number=p.innings_number,
                over_number=p.over_number,
                predicted_bucket=p.predicted_bucket,
                status="settled" if r else "pending",
                actual_runs=r.actual_runs if r else None,
                actual_bucket=r.actual_bucket if r else None,
                is_correct=r.is_correct if r else None,
                points_awarded=r.points_awarded if r else None,
                created_at=p.created_at,
            )
        )
    return out


@router.post("/{match_id}/predictions", response_model=PredictionOut, status_code=status.HTTP_201_CREATED)
async def create_prediction(
    match_id: str,
    payload: PredictionRequest,
    user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> PredictionOut:
    if not await redis_bus.check_rate_limit(f"pred:rl:{user.id}", limit=12, window_seconds=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded for predictions. Please wait a minute.",
        )
    match_res = await db.execute(select(Match).where(Match.id == match_id))
    match = match_res.scalar_one_or_none()
    if not match:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    innings_num = payload.innings_number or match.current_innings_number
    inn_res = await db.execute(
        select(Innings).where(
            Innings.match_id == match_id,
            Innings.innings_number == innings_num,
        )
    )
    inn = inn_res.scalar_one_or_none()
    if not inn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Innings not found")

    current_completed_overs = inn.legal_balls // 6
    target_over = payload.over_number if payload.over_number is not None else current_completed_overs + 2
    # Lock if the over has already started (unless predicting the upcoming over)
    if target_over <= current_completed_overs or (
        target_over == current_completed_overs + 1 and inn.legal_balls % 6 > 0
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Predictions for over {target_over} are locked because the over has already started",
        )

    pred = Prediction(
        user_id=user.id,
        match_id=match_id,
        innings_number=innings_num,
        over_number=target_over,
        predicted_bucket=payload.predicted_bucket,
    )
    db.add(pred)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already submitted a prediction for over {target_over}",
        ) from exc

    await db.refresh(pred)
    return PredictionOut(
        id=pred.id,
        match_id=pred.match_id,
        innings_number=pred.innings_number,
        over_number=pred.over_number,
        predicted_bucket=pred.predicted_bucket,
        status="pending",
        created_at=pred.created_at,
    )
