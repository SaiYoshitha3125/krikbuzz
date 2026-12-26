from collections import defaultdict
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Ball, Innings, Match
from app.ws_manager import ball_to_dict


def format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def bucket_for_runs(runs: int) -> str:
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def compute_run_rate(runs: int, legal_balls: int) -> float:
    if legal_balls <= 0:
        return 0.0
    return round((runs * 6) / legal_balls, 2)


def compute_required_run_rate(
    runs: int,
    legal_balls: int,
    overs_limit: int,
    target_runs: int | None,
) -> float | None:
    if target_runs is None:
        return None
    remaining_balls = max(0, overs_limit * 6 - legal_balls)
    runs_needed = max(0, target_runs - runs)
    if remaining_balls == 0:
        return 0.0 if runs_needed == 0 else 99.99
    return round((runs_needed * 6) / remaining_balls, 2)


async def compute_match_snapshot(
    db: AsyncSession,
    match_id: str,
    online_fans: int = 0,
) -> dict[str, Any] | None:
    match_res = await db.execute(select(Match).where(Match.id == match_id))
    match = match_res.scalar_one_or_none()
    if not match:
        return None

    inn_res = await db.execute(
        select(Innings)
        .where(Innings.match_id == match_id)
        .order_by(Innings.innings_number.asc())
    )
    innings_list = list(inn_res.scalars().all())

    balls_res = await db.execute(
        select(Ball)
        .where(Ball.match_id == match_id)
        .order_by(Ball.seq.asc())
    )
    all_balls = list(balls_res.scalars().all())

    innings_out = []
    current_innings_out = None
    for inn in innings_list:
        rr = compute_run_rate(inn.runs, inn.legal_balls)
        rrr = compute_required_run_rate(inn.runs, inn.legal_balls, match.overs_limit, inn.target_runs)
        item = {
            "innings_number": inn.innings_number,
            "batting_team": inn.batting_team,
            "bowling_team": inn.bowling_team,
            "runs": inn.runs,
            "wickets": inn.wickets,
            "legal_balls": inn.legal_balls,
            "overs_display": format_overs(inn.legal_balls),
            "extras": inn.extras,
            "run_rate": rr,
            "required_run_rate": rrr,
            "target_runs": inn.target_runs,
            "is_completed": inn.is_completed,
        }
        innings_out.append(item)
        if inn.innings_number == match.current_innings_number:
            current_innings_out = item

    current_balls = [b for b in all_balls if b.innings_number == match.current_innings_number]

    # Batsman stats
    bat_stats: dict[str, dict[str, Any]] = {}
    bowl_stats: dict[str, dict[str, Any]] = {}
    over_runs_map: dict[tuple[str, int], int] = defaultdict(int)
    over_legal_map: dict[tuple[str, int], int] = defaultdict(int)

    partnership_runs = 0
    partnership_balls = 0

    for b in current_balls:
        if b.batsman not in bat_stats:
            bat_stats[b.batsman] = {
                "name": b.batsman,
                "runs": 0,
                "balls": 0,
                "fours": 0,
                "sixes": 0,
                "strike_rate": 0.0,
                "is_out": False,
                "dismissal": None,
                "on_strike": False,
            }
        if b.non_striker not in bat_stats:
            bat_stats[b.non_striker] = {
                "name": b.non_striker,
                "runs": 0,
                "balls": 0,
                "fours": 0,
                "sixes": 0,
                "strike_rate": 0.0,
                "is_out": False,
                "dismissal": None,
                "on_strike": False,
            }

        bat_stats[b.batsman]["runs"] += b.runs_batter
        if b.extra_type != "wide":
            bat_stats[b.batsman]["balls"] += 1
        if b.is_four:
            bat_stats[b.batsman]["fours"] += 1
        if b.is_six:
            bat_stats[b.batsman]["sixes"] += 1

        if b.is_wicket and b.dismissed_player:
            target_bat = bat_stats.get(b.dismissed_player)
            if target_bat:
                target_bat["is_out"] = True
                target_bat["dismissal"] = f"{b.wicket_kind or 'out'} b {b.bowler}"
            partnership_runs = 0
            partnership_balls = 0
        else:
            partnership_runs += b.runs_batter + b.runs_extras
            if b.is_legal:
                partnership_balls += 1

        if b.bowler not in bowl_stats:
            bowl_stats[b.bowler] = {
                "name": b.bowler,
                "legal_balls": 0,
                "overs": "0.0",
                "maidens": 0,
                "runs": 0,
                "wickets": 0,
                "economy": 0.0,
            }
        bowl = bowl_stats[b.bowler]
        if b.is_legal:
            bowl["legal_balls"] += 1
            over_legal_map[(b.bowler, b.over_number)] += 1
        bowl_runs = b.runs_batter + (b.runs_extras if b.extra_type in ("wide", "noball") else 0)
        bowl["runs"] += bowl_runs
        over_runs_map[(b.bowler, b.over_number)] += bowl_runs
        if b.is_wicket and b.wicket_kind not in ("run out",):
            bowl["wickets"] += 1

    # Finalize strike rates, economies, maidens
    for st in bat_stats.values():
        st["strike_rate"] = round((st["runs"] * 100) / st["balls"], 1) if st["balls"] > 0 else 0.0

    for (bowler_name, over_num), legal_cnt in over_legal_map.items():
        if legal_cnt == 6 and over_runs_map[(bowler_name, over_num)] == 0:
            bowl_stats[bowler_name]["maidens"] += 1

    for st in bowl_stats.values():
        st["overs"] = format_overs(st["legal_balls"])
        st["economy"] = round((st["runs"] * 6) / st["legal_balls"], 2) if st["legal_balls"] > 0 else 0.0

    if current_balls:
        last_b = current_balls[-1]
        if last_b.batsman in bat_stats and not bat_stats[last_b.batsman]["is_out"]:
            bat_stats[last_b.batsman]["on_strike"] = True

    latest_seq = all_balls[-1].seq if all_balls else 0
    recent_balls = [ball_to_dict(b) for b in all_balls[-24:]]

    return {
        "match": {
            "id": match.id,
            "title": match.title,
            "tournament": match.tournament,
            "venue": match.venue,
            "team_a": match.team_a,
            "team_a_short": match.team_a_short,
            "team_b": match.team_b,
            "team_b_short": match.team_b_short,
            "overs_limit": match.overs_limit,
            "status": match.status,
            "current_innings_number": match.current_innings_number,
            "toss_info": match.toss_info,
            "innings": innings_out,
        },
        "current_innings": current_innings_out,
        "partnership": {
            "runs": partnership_runs,
            "balls": partnership_balls,
        },
        "batsmen": list(bat_stats.values()),
        "bowlers": list(bowl_stats.values()),
        "recent_balls": recent_balls,
        "latest_seq": latest_seq,
        "online_fans": online_fans,
    }
