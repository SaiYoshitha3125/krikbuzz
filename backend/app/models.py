from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)
    favorite_team: Mapped[str] = mapped_column(String(16), default="IND", nullable=False)
    avatar_color: Mapped[str] = mapped_column(String(20), default="#10b981", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    tournament: Mapped[str] = mapped_column(String(160), nullable=False)
    venue: Mapped[str] = mapped_column(String(160), nullable=False)
    team_a: Mapped[str] = mapped_column(String(80), nullable=False)
    team_a_short: Mapped[str] = mapped_column(String(10), nullable=False)
    team_b: Mapped[str] = mapped_column(String(80), nullable=False)
    team_b_short: Mapped[str] = mapped_column(String(10), nullable=False)
    overs_limit: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="live", nullable=False)
    current_innings_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    toss_info: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    innings: Mapped[list["Innings"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )


class Innings(Base):
    __tablename__ = "innings"
    __table_args__ = (
        UniqueConstraint("match_id", "innings_number", name="uq_innings_match_num"),
        Index("ix_innings_match_id", "match_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_team: Mapped[str] = mapped_column(String(80), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(80), nullable=False)
    runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    legal_balls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extras: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    target_runs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    match: Mapped["Match"] = relationship(back_populates="innings")


class Ball(Base):
    __tablename__ = "balls"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        Index("ix_balls_match_seq", "match_id", "seq"),
        Index("ix_balls_match_innings_over", "match_id", "innings_number", "over_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_in_over: Mapped[int] = mapped_column(Integer, nullable=False)
    legal_ball_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batsman: Mapped[str] = mapped_column(String(80), nullable=False)
    non_striker: Mapped[str] = mapped_column(String(80), nullable=False)
    bowler: Mapped[str] = mapped_column(String(80), nullable=False)
    runs_batter: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    runs_extras: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extra_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_wicket: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    wicket_kind: Mapped[str | None] = mapped_column(String(32), nullable=True)
    dismissed_player: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_four: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_six: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_legal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    commentary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ai_commentary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    overs_display: Mapped[str] = mapped_column(String(16), default="0.0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "match_id",
            "innings_number",
            "over_number",
            name="uq_prediction_user_match_innings_over",
        ),
        Index("ix_predictions_match_innings_over", "match_id", "innings_number", "over_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_bucket: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PredictionResult(Base):
    __tablename__ = "prediction_results"
    __table_args__ = (
        Index("ix_pred_results_match_user", "match_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prediction_id: Mapped[int] = mapped_column(
        ForeignKey("predictions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_runs: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_bucket: Mapped[str] = mapped_column(String(16), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    points_awarded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    settled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_match_created", "match_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    username: Mapped[str] = mapped_column(String(40), nullable=False)
    avatar_color: Mapped[str] = mapped_column(String(20), default="#10b981", nullable=False)
    team_tag: Mapped[str] = mapped_column(String(16), default="IND", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    reactions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    moderation_reason: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class LeaderboardScore(Base):
    __tablename__ = "leaderboard_scores"
    __table_args__ = (
        UniqueConstraint("user_id", "match_id", name="uq_leaderboard_user_match"),
        Index("ix_leaderboard_match_points", "match_id", "points"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    match_id: Mapped[str] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), nullable=False)
    username: Mapped[str] = mapped_column(String(40), nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_predictions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_predictions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    best_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
