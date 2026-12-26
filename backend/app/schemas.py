from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class SignupRequest(BaseModel):
    username: str = Field(min_length=2, max_length=40)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    favorite_team: str = Field(default="IND", max_length=16)


class LoginRequest(BaseModel):
    username_or_email: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    role: str
    favorite_team: str
    avatar_color: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Match & Balls ---
class InningsOut(BaseModel):
    innings_number: int
    batting_team: str
    bowling_team: str
    runs: int
    wickets: int
    legal_balls: int
    overs_display: str
    extras: int
    run_rate: float
    required_run_rate: float | None = None
    target_runs: int | None = None
    is_completed: bool


class MatchOut(BaseModel):
    id: str
    title: str
    tournament: str
    venue: str
    team_a: str
    team_a_short: str
    team_b: str
    team_b_short: str
    overs_limit: int
    status: str
    current_innings_number: int
    toss_info: str
    innings: list[InningsOut] = []
    data_source: Literal["ipl_live", "demo"] = "demo"
    provider_status: Literal["LIVE", "DELAYED", "DATA UNAVAILABLE"] = "LIVE"
    last_updated_at: str | None = None
    team_a_logo: str | None = None
    team_b_logo: str | None = None
    start_time: str | None = None
    result_summary: str | None = None


class BallOut(BaseModel):
    id: int
    match_id: str
    innings_number: int
    seq: int
    over_number: int
    ball_in_over: int
    legal_ball_number: int
    batsman: str
    non_striker: str
    bowler: str
    runs_batter: int
    runs_extras: int
    extra_type: str | None = None
    is_wicket: bool
    wicket_kind: str | None = None
    dismissed_player: str | None = None
    is_four: bool
    is_six: bool
    is_legal: bool
    commentary: str
    ai_commentary: str
    total_runs: int
    total_wickets: int
    overs_display: str
    created_at: datetime


class DataAvailabilityOut(BaseModel):
    scorecard_available: bool = True
    ball_by_ball_available: bool = True
    message: str | None = None


class MatchSnapshotOut(BaseModel):
    match: MatchOut
    current_innings: InningsOut | None
    partnership: dict[str, Any]
    batsmen: list[dict[str, Any]]
    bowlers: list[dict[str, Any]]
    recent_balls: list[BallOut]
    latest_seq: int
    online_fans: int
    data_source: Literal["ipl_live", "demo"] = "demo"
    provider_status: Literal["LIVE", "DELAYED", "DATA UNAVAILABLE"] = "LIVE"
    last_updated_at: str | None = None
    data_availability: DataAvailabilityOut = Field(default_factory=DataAvailabilityOut)


# --- Predictions ---
class PredictionRequest(BaseModel):
    innings_number: int | None = None
    over_number: int | None = None
    predicted_bucket: Literal["0-5", "6-10", "11+"]


class PredictionOut(BaseModel):
    id: int
    match_id: str
    innings_number: int
    over_number: int
    predicted_bucket: str
    status: Literal["pending", "settled"]
    actual_runs: int | None = None
    actual_bucket: str | None = None
    is_correct: bool | None = None
    points_awarded: int | None = None
    created_at: datetime


# --- Leaderboard ---
class LeaderboardEntryOut(BaseModel):
    rank: int
    user_id: int
    username: str
    points: int
    correct_predictions: int
    total_predictions: int
    current_streak: int
    best_streak: int


# --- Chat ---
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=400)
    team_tag: str | None = Field(default=None, max_length=16)
    action: Literal["message", "react"] = "message"
    message_id: int | None = None
    emoji: str | None = Field(default=None, max_length=16)


class ChatMessageOut(BaseModel):
    id: int
    match_id: str
    user_id: int
    username: str
    avatar_color: str
    team_tag: str
    message: str
    reactions: dict[str, int]
    is_flagged: bool
    created_at: datetime


# --- AI Ask the Match ---
class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class AskResponse(BaseModel):
    answer: str
    grounded_facts: dict[str, Any]
    provider: str


# --- Simulate ---
class SimulateRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=30)
    outcome: Literal["auto", "0", "1", "2", "4", "6", "W", "WD", "NB"] = "auto"
