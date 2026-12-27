import random
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import create_access_token, hash_password, require_user, verify_password
from app.database import get_db
from app.models import LeaderboardScore, User
from app.redis_client import redis_bus
from app.schemas import AuthResponse, LoginRequest, SignupRequest, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])

AVATAR_COLORS = ["#10b981", "#38bdf8", "#a855f7", "#f59e0b", "#ec4899", "#84cc16"]


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        favorite_team=user.favorite_team,
        avatar_color=user.avatar_color,
    )


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not await redis_bus.check_rate_limit(f"auth:signup:{client_ip}", limit=10, window_seconds=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many signup attempts. Please wait a minute.",
        )
    existing = await db.execute(
        select(User).where(
            or_(User.username == payload.username.strip(), User.email == payload.email.lower())
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already registered",
        )

    user = User(
        username=payload.username.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role="user",
        favorite_team=payload.favorite_team.upper(),
        avatar_color=random.choice(AVATAR_COLORS),
    )
    db.add(user)
    await db.flush()

    db.add(
        LeaderboardScore(
            user_id=user.id,
            match_id="demo",
            username=user.username,
            points=0,
            correct_predictions=0,
            total_predictions=0,
            current_streak=0,
            best_streak=0,
        )
    )
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user)
    return AuthResponse(access_token=token, user=_user_out(user))


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not await redis_bus.check_rate_limit(f"auth:login:{client_ip}", limit=15, window_seconds=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait a minute.",
        )
    ident = payload.username_or_email.strip()
    res = await db.execute(
        select(User).where(or_(User.username == ident, User.email == ident.lower()))
    )
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    token = create_access_token(user)
    return AuthResponse(access_token=token, user=_user_out(user))


@router.get("/me", response_model=UserOut)
async def get_me(user: User = Depends(require_user)) -> UserOut:
    return _user_out(user)
