import asyncio
import logging
import random
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_service import ai_service
from app.auth import hash_password
from app.database import AsyncSessionLocal
from app.models import (
    Ball,
    ChatMessage,
    Innings,
    LeaderboardScore,
    Match,
    Prediction,
    PredictionResult,
    User,
)
from app.scoring import bucket_for_runs, format_overs
from app.ws_manager import ball_to_dict, ws_manager

logger = logging.getLogger("krikbuzz.simulator")

TEAM_A_LINEUP = [
    "R. Sharma",
    "Y. Jaiswal",
    "V. Kohli",
    "S. Yadav",
    "H. Pandya",
    "R. Pant",
    "R. Jadeja",
    "A. Patel",
    "J. Bumrah",
    "M. Siraj",
    "A. Singh",
]

TEAM_B_BOWLERS = [
    "M. Starc",
    "P. Cummins",
    "J. Hazlewood",
    "A. Zampa",
    "M. Stoinis",
]

TEAM_B_LINEUP = [
    "T. Head",
    "M. Marsh",
    "S. Smith",
    "G. Maxwell",
    "M. Stoinis",
    "T. David",
    "J. Inglis",
    "P. Cummins",
    "M. Starc",
    "A. Zampa",
    "J. Hazlewood",
]

TEAM_A_BOWLERS = [
    "J. Bumrah",
    "A. Singh",
    "M. Siraj",
    "H. Pandya",
    "A. Patel",
]

WICKET_KINDS = ["caught", "bowled", "lbw", "caught behind"]

_match_locks: dict[str, asyncio.Lock] = {}


def _get_lock(match_id: str) -> asyncio.Lock:
    if match_id not in _match_locks:
        _match_locks[match_id] = asyncio.Lock()
    return _match_locks[match_id]


async def seed_demo_data() -> None:
    """Seed the demo match, initial innings, opening balls, sample users & leaderboard."""
    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(Match).where(Match.id == "demo"))
        if existing.scalar_one_or_none():
            return

        match = Match(
            id="demo",
            title="India vs Australia — 3rd T20I",
            tournament="Border-Gavaskar T20 Series",
            venue="Melbourne Cricket Ground",
            team_a="India",
            team_a_short="IND",
            team_b="Australia",
            team_b_short="AUS",
            overs_limit=20,
            status="live",
            current_innings_number=2,
            toss_info="Australia won the toss and elected to bat first",
        )
        db.add(match)

        inn1 = Innings(
            match_id="demo",
            innings_number=1,
            batting_team="Australia",
            bowling_team="India",
            runs=184,
            wickets=6,
            legal_balls=120,
            extras=9,
            target_runs=None,
            is_completed=True,
        )
        inn2 = Innings(
            match_id="demo",
            innings_number=2,
            batting_team="India",
            bowling_team="Australia",
            runs=0,
            wickets=0,
            legal_balls=0,
            extras=0,
            target_runs=185,
            is_completed=False,
        )
        db.add_all([inn1, inn2])

        # Seed demo users for realistic leaderboard & chat
        demo_users = [
            ("CricketOracle", "oracle@krikbuzz.live", "IND", "#10b981", 145, 11, 14, 4, 5),
            ("YorkerKing", "yorker@krikbuzz.live", "AUS", "#eab308", 120, 9, 14, 2, 4),
            ("BoundaryBot", "boundary@krikbuzz.live", "IND", "#38bdf8", 95, 8, 13, 1, 3),
            ("SpinWizard", "spin@krikbuzz.live", "IND", "#a855f7", 70, 6, 12, 0, 2),
        ]
        pw_hash = hash_password("krikbuzz123")
        created_users: list[User] = []
        for uname, email, team, color, pts, corr, tot, c_str, b_str in demo_users:
            u = User(
                username=uname,
                email=email,
                password_hash=pw_hash,
                role="user",
                favorite_team=team,
                avatar_color=color,
            )
            db.add(u)
            await db.flush()
            created_users.append(u)
            db.add(
                LeaderboardScore(
                    user_id=u.id,
                    match_id="demo",
                    username=uname,
                    points=pts,
                    correct_predictions=corr,
                    total_predictions=tot,
                    current_streak=c_str,
                    best_streak=b_str,
                )
            )

        # Seed initial fan chat messages
        db.add_all(
            [
                ChatMessage(
                    match_id="demo",
                    user_id=created_users[0].id,
                    username=created_users[0].username,
                    avatar_color=created_users[0].avatar_color,
                    team_tag="IND",
                    message="What a chase brewing at the MCG! 185 is right in the slot.",
                    reactions={"🔥": 6, "🏏": 4},
                ),
                ChatMessage(
                    match_id="demo",
                    user_id=created_users[1].id,
                    username=created_users[1].username,
                    avatar_color=created_users[1].avatar_color,
                    team_tag="AUS",
                    message="Starc and Cummins under lights will be a real test!",
                    reactions={"⚡": 5},
                ),
            ]
        )
        await db.commit()

    # Simulate 18 initial balls (3 overs) so the match centre opens with rich live state
    preset_outcomes = [
        "1", "4", "0", "6", "1", "0",
        "2", "0", "4", "W", "1", "0",
        "6", "1", "2", "4", "0", "1",
    ]
    for oc in preset_outcomes:
        await simulate_next_ball("demo", outcome=oc, skip_ai=True)


async def _enrich_ai_commentary(ball_id: int, match_id: str, ball_payload: dict[str, Any]) -> None:
    try:
        ai_text = await ai_service.generate_ball_commentary(ball_payload)
        async with AsyncSessionLocal() as db:
            res = await db.execute(select(Ball).where(Ball.id == ball_id))
            ball = res.scalar_one_or_none()
            if ball:
                ball.ai_commentary = ai_text
                await db.commit()
        await ws_manager.broadcast(
            match_id,
            {
                "type": "ai_commentary",
                "data": {"seq": ball_payload["seq"], "ai_commentary": ai_text},
            },
        )
    except Exception as exc:
        logger.debug("AI commentary enrichment skipped: %s", exc)


async def _settle_over_predictions(
    db: AsyncSession,
    match_id: str,
    innings_number: int,
    over_number: int,
) -> list[dict[str, Any]]:
    # Compute total runs in this over from DB
    balls_res = await db.execute(
        select(Ball).where(
            Ball.match_id == match_id,
            Ball.innings_number == innings_number,
            Ball.over_number == over_number,
        )
    )
    over_balls = list(balls_res.scalars().all())
    actual_runs = sum(b.runs_batter + b.runs_extras for b in over_balls)
    actual_bucket = bucket_for_runs(actual_runs)

    preds_res = await db.execute(
        select(Prediction).where(
            Prediction.match_id == match_id,
            Prediction.innings_number == innings_number,
            Prediction.over_number == over_number,
        )
    )
    preds = list(preds_res.scalars().all())
    settled_events: list[dict[str, Any]] = []

    for pred in preds:
        existing_res = await db.execute(
            select(PredictionResult).where(PredictionResult.prediction_id == pred.id)
        )
        if existing_res.scalar_one_or_none():
            continue

        is_correct = pred.predicted_bucket == actual_bucket

        lb_res = await db.execute(
            select(LeaderboardScore).where(
                LeaderboardScore.user_id == pred.user_id,
                LeaderboardScore.match_id == match_id,
            )
        )
        lb = lb_res.scalar_one_or_none()
        if not lb:
            user_res = await db.execute(select(User).where(User.id == pred.user_id))
            user = user_res.scalar_one()
            lb = LeaderboardScore(
                user_id=pred.user_id,
                match_id=match_id,
                username=user.username,
                points=0,
                correct_predictions=0,
                total_predictions=0,
                current_streak=0,
                best_streak=0,
            )
            db.add(lb)

        lb.total_predictions += 1
        if is_correct:
            lb.correct_predictions += 1
            lb.current_streak += 1
            lb.best_streak = max(lb.best_streak, lb.current_streak)
            points_awarded = 10 + (5 if lb.current_streak >= 2 else 0)
            lb.points += points_awarded
        else:
            lb.current_streak = 0
            points_awarded = 0

        result_row = PredictionResult(
            prediction_id=pred.id,
            user_id=pred.user_id,
            match_id=match_id,
            innings_number=innings_number,
            over_number=over_number,
            actual_runs=actual_runs,
            actual_bucket=actual_bucket,
            is_correct=is_correct,
            points_awarded=points_awarded,
        )
        db.add(result_row)
        settled_events.append(
            {
                "user_id": pred.user_id,
                "over_number": over_number,
                "innings_number": innings_number,
                "actual_runs": actual_runs,
                "actual_bucket": actual_bucket,
                "is_correct": is_correct,
                "points_awarded": points_awarded,
            }
        )

    return settled_events


def _choose_weighted_outcome() -> str:
    outcomes = ["0", "1", "2", "3", "4", "6", "W", "WD", "NB"]
    weights = [26, 30, 12, 3, 14, 7, 4, 3, 1]
    return random.choices(outcomes, weights=weights, k=1)[0]


async def simulate_next_ball(
    match_id: str = "demo",
    outcome: str = "auto",
    skip_ai: bool = False,
) -> dict[str, Any] | None:
    """Generate the next delivery, persist to DB, settle completed overs, and broadcast via WS."""
    lock = _get_lock(match_id)
    async with lock:
        async with AsyncSessionLocal() as db:
            match_res = await db.execute(select(Match).where(Match.id == match_id))
            match = match_res.scalar_one_or_none()
            if not match:
                return None

            inn_res = await db.execute(
                select(Innings).where(
                    Innings.match_id == match_id,
                    Innings.innings_number == match.current_innings_number,
                )
            )
            inn = inn_res.scalar_one_or_none()
            if not inn:
                return None

            # If demo innings finished, smoothly reset innings 2 for continuous live demo
            if inn.is_completed or match.status == "completed":
                inn.runs = 0
                inn.wickets = 0
                inn.legal_balls = 0
                inn.extras = 0
                inn.is_completed = False
                match.status = "live"

            max_seq_res = await db.execute(
                select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match_id)
            )
            next_seq = int(max_seq_res.scalar_one()) + 1

            # Determine active batsmen & bowler from recent balls in current innings
            inn_balls_res = await db.execute(
                select(Ball)
                .where(
                    Ball.match_id == match_id,
                    Ball.innings_number == inn.innings_number,
                )
                .order_by(Ball.seq.desc())
                .limit(20)
            )
            recent_inn_balls = list(inn_balls_res.scalars().all())

            lineup = TEAM_A_LINEUP if inn.batting_team == match.team_a else TEAM_B_LINEUP
            bowlers = TEAM_B_BOWLERS if inn.batting_team == match.team_a else TEAM_A_BOWLERS

            if not recent_inn_balls or (inn.legal_balls == 0 and inn.runs == 0 and inn.extras == 0):
                striker = lineup[0]
                non_striker = lineup[1]
            else:
                last = recent_inn_balls[0]
                striker = last.batsman
                non_striker = last.non_striker
                if last.is_wicket:
                    next_idx = min(inn.wickets + 1, len(lineup) - 1)
                    striker = lineup[next_idx]
                elif (last.runs_batter + (last.runs_extras if last.extra_type in ("bye", "legbye") else 0)) % 2 == 1:
                    striker, non_striker = non_striker, striker
                # End of over rotation
                if last.is_legal and (inn.legal_balls % 6 == 0):
                    striker, non_striker = non_striker, striker

            current_over = inn.legal_balls // 6
            bowler = bowlers[current_over % len(bowlers)]

            chosen = _choose_weighted_outcome() if outcome == "auto" else outcome

            runs_batter = 0
            runs_extras = 0
            extra_type = None
            is_wicket = False
            wicket_kind = None
            dismissed_player = None
            is_four = False
            is_six = False
            is_legal = True

            if chosen == "WD":
                runs_extras = 1
                extra_type = "wide"
                is_legal = False
            elif chosen == "NB":
                runs_extras = 1
                extra_type = "noball"
                is_legal = False
            elif chosen == "W":
                is_wicket = True
                wicket_kind = random.choice(WICKET_KINDS)
                dismissed_player = striker
            else:
                runs_batter = int(chosen)
                is_four = runs_batter == 4
                is_six = runs_batter == 6

            inn.runs += runs_batter + runs_extras
            inn.extras += runs_extras
            if is_wicket:
                inn.wickets += 1
            if is_legal:
                inn.legal_balls += 1

            over_number = current_over + 1
            ball_in_over = (inn.legal_balls % 6) or (6 if is_legal else 1)
            overs_display = format_overs(inn.legal_balls)

            if is_wicket:
                commentary = f"OUT! {bowler} gets {dismissed_player} ({wicket_kind})!"
            elif is_six:
                commentary = f"SIX! {striker} sends {bowler} soaring over the boundary!"
            elif is_four:
                commentary = f"FOUR! Crisp boundary from {striker} off {bowler}."
            elif extra_type == "wide":
                commentary = f"Wide ball from {bowler}, 1 extra run."
            elif extra_type == "noball":
                commentary = f"No ball by {bowler}! Free hit next."
            elif runs_batter == 0:
                commentary = f"Dot ball. {bowler} keeps it tight to {striker}."
            else:
                commentary = f"{striker} takes {runs_batter} {'run' if runs_batter == 1 else 'runs'} off {bowler}."

            ball = Ball(
                match_id=match_id,
                innings_number=inn.innings_number,
                seq=next_seq,
                over_number=over_number,
                ball_in_over=ball_in_over,
                legal_ball_number=inn.legal_balls,
                batsman=striker,
                non_striker=non_striker,
                bowler=bowler,
                runs_batter=runs_batter,
                runs_extras=runs_extras,
                extra_type=extra_type,
                is_wicket=is_wicket,
                wicket_kind=wicket_kind,
                dismissed_player=dismissed_player,
                is_four=is_four,
                is_six=is_six,
                is_legal=is_legal,
                commentary=commentary,
                ai_commentary=commentary,
                total_runs=inn.runs,
                total_wickets=inn.wickets,
                overs_display=overs_display,
            )
            db.add(ball)

            # Check innings/match completion
            target_chased = inn.target_runs is not None and inn.runs >= inn.target_runs
            all_out = inn.wickets >= 10
            overs_done = inn.legal_balls >= match.overs_limit * 6
            if target_chased or all_out or overs_done:
                inn.is_completed = True
                match.status = "completed"

            await db.flush()

            settled_events: list[dict[str, Any]] = []
            if is_legal and inn.legal_balls % 6 == 0:
                settled_events = await _settle_over_predictions(
                    db, match_id, inn.innings_number, over_number
                )

            await db.commit()
            await db.refresh(ball)
            payload = ball_to_dict(ball)

        await ws_manager.broadcast(match_id, {"type": "ball", "data": payload})
        for ev in settled_events:
            await ws_manager.broadcast(match_id, {"type": "prediction_settled", "data": ev})

        if not skip_ai:
            asyncio.create_task(_enrich_ai_commentary(ball.id, match_id, payload))

        return payload
