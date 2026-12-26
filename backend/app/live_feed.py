import asyncio
import logging
from typing import Any

import httpx
from sqlalchemy import func, select

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models import Ball, Innings, Match
from app.scoring import format_overs
from app.simulator import _enrich_ai_commentary, _settle_over_predictions
from app.ws_manager import ball_to_dict, ws_manager

logger = logging.getLogger("krikbuzz.live_feed")
settings = get_settings()

CRICAPI_BASE = "https://api.cricapi.com/v1"


class LiveCricketFeedIngestor:
    """Polls CricketData.org (CricAPI) for live IPL/T20 matches and streams balls via WebSocket."""

    def __init__(self) -> None:
        self.last_error: str | None = None
        self.active_external_id: str | None = None

    @property
    def is_enabled(self) -> bool:
        return bool(settings.cricapi_key.strip())

    async def _fetch_json(self, client: httpx.AsyncClient, path: str, params: dict[str, Any]) -> dict[str, Any] | None:
        try:
            resp = await client.get(f"{CRICAPI_BASE}/{path}", params={"apikey": settings.cricapi_key, **params})
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "success":
                self.last_error = data.get("reason") or "CricAPI returned non-success status"
                return None
            self.last_error = None
            return data
        except Exception as exc:
            self.last_error = str(exc)
            logger.warning("CricAPI request %s failed: %s", path, exc)
            return None

    async def _discover_live_match(self, client: httpx.AsyncClient) -> dict[str, Any] | None:
        if settings.live_match_external_id:
            info = await self._fetch_json(client, "match_info", {"id": settings.live_match_external_id})
            return info.get("data") if info else None

        res = await self._fetch_json(client, "currentMatches", {"offset": 0})
        if not res:
            return None
        matches = res.get("data") or []
        # Prefer live IPL matches, then any live T20 match
        for m in matches:
            name = (m.get("name") or "").lower()
            series = (m.get("series_id") or "").lower()
            if m.get("matchStarted") and not m.get("matchEnded") and ("ipl" in name or "indian premier league" in series):
                return m
        for m in matches:
            if m.get("matchStarted") and not m.get("matchEnded"):
                return m
        return None

    async def poll_once(self) -> None:
        if not self.is_enabled:
            return

        async with httpx.AsyncClient(timeout=8.0) as client:
            ext_match = await self._discover_live_match(client)
            if not ext_match:
                return

            ext_id = ext_match.get("id")
            if not ext_id:
                return
            self.active_external_id = ext_id
            match_id = f"live-{ext_id[:12]}"

            bbb = await self._fetch_json(client, "match_bbb", {"id": ext_id})
            bbb_data = (bbb or {}).get("data") or {}
            deliveries = bbb_data.get("bbb") or []

            teams = ext_match.get("teams") or ["Team A", "Team B"]
            team_info = ext_match.get("teamInfo") or []
            team_a = teams[0] if len(teams) > 0 else "Team A"
            team_b = teams[1] if len(teams) > 1 else "Team B"
            short_a = (team_info[0].get("shortname") if len(team_info) > 0 else team_a[:3]).upper()
            short_b = (team_info[1].get("shortname") if len(team_info) > 1 else team_b[:3]).upper()

            new_ball_events: list[tuple[int, dict[str, Any]]] = []
            settled_events: list[dict[str, Any]] = []

            async with AsyncSessionLocal() as db:
                m_res = await db.execute(select(Match).where(Match.id == match_id))
                match = m_res.scalar_one_or_none()
                if not match:
                    match = Match(
                        id=match_id,
                        title=ext_match.get("name") or f"{team_a} vs {team_b}",
                        tournament=ext_match.get("matchType", "T20").upper() + " Live Feed",
                        venue=ext_match.get("venue") or "Live Stadium",
                        team_a=team_a,
                        team_a_short=short_a,
                        team_b=team_b,
                        team_b_short=short_b,
                        overs_limit=20,
                        status="live" if not ext_match.get("matchEnded") else "completed",
                        current_innings_number=1,
                        toss_info=ext_match.get("status") or "",
                    )
                    db.add(match)
                    await db.flush()
                else:
                    match.status = "live" if not ext_match.get("matchEnded") else "completed"
                    match.toss_info = ext_match.get("status") or match.toss_info

                max_seq_res = await db.execute(
                    select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match_id)
                )
                current_max_seq = int(max_seq_res.scalar_one())

                # Ingest deliveries in chronological order if CricAPI provides them
                sorted_deliveries = sorted(deliveries, key=lambda d: (int(d.get("inning", 1)), int(d.get("over", 0)), int(d.get("ball", 0))))
                for idx, d in enumerate(sorted_deliveries, start=1):
                    if idx <= current_max_seq:
                        continue

                    inn_num = int(d.get("inning", 1))
                    match.current_innings_number = inn_num

                    inn_res = await db.execute(
                        select(Innings).where(Innings.match_id == match_id, Innings.innings_number == inn_num)
                    )
                    inn = inn_res.scalar_one_or_none()
                    if not inn:
                        inn = Innings(
                            match_id=match_id,
                            innings_number=inn_num,
                            batting_team=team_a if inn_num == 1 else team_b,
                            bowling_team=team_b if inn_num == 1 else team_a,
                            runs=0,
                            wickets=0,
                            legal_balls=0,
                            extras=0,
                            is_completed=False,
                        )
                        db.add(inn)
                        await db.flush()

                    runs_batter = int(d.get("runs", 0))
                    extras = int(d.get("extras", 0))
                    extra_type = d.get("extraType")
                    is_legal = extra_type not in ("wide", "noball", "wd", "nb")
                    is_wicket = bool(d.get("wicket", False))
                    is_four = runs_batter == 4
                    is_six = runs_batter == 6

                    inn.runs += runs_batter + extras
                    inn.extras += extras
                    if is_wicket:
                        inn.wickets += 1
                    if is_legal:
                        inn.legal_balls += 1

                    over_num = int(d.get("over", inn.legal_balls // 6)) + 1
                    ball_in_over = int(d.get("ball", (inn.legal_balls % 6) or 6))
                    overs_disp = format_overs(inn.legal_balls)
                    batsman = (d.get("batsman") or {}).get("name", "Batter")
                    bowler = (d.get("bowler") or {}).get("name", "Bowler")
                    comm = d.get("commentary") or f"{bowler} to {batsman}, {runs_batter} runs."

                    ball = Ball(
                        match_id=match_id,
                        innings_number=inn_num,
                        seq=idx,
                        over_number=over_num,
                        ball_in_over=ball_in_over,
                        legal_ball_number=inn.legal_balls,
                        batsman=batsman,
                        non_striker="Partner",
                        bowler=bowler,
                        runs_batter=runs_batter,
                        runs_extras=extras,
                        extra_type=extra_type,
                        is_wicket=is_wicket,
                        wicket_kind=d.get("wicketType"),
                        dismissed_player=batsman if is_wicket else None,
                        is_four=is_four,
                        is_six=is_six,
                        is_legal=is_legal,
                        commentary=comm,
                        ai_commentary=comm,
                        total_runs=inn.runs,
                        total_wickets=inn.wickets,
                        overs_display=overs_disp,
                    )
                    db.add(ball)
                    await db.flush()

                    if is_legal and inn.legal_balls % 6 == 0:
                        settled_events.extend(await _settle_over_predictions(db, match_id, inn_num, over_num))

                    new_ball_events.append((ball.id, ball_to_dict(ball)))

                await db.commit()

            for ball_id, payload in new_ball_events:
                await ws_manager.broadcast(match_id, {"type": "ball", "data": payload})
                asyncio.create_task(_enrich_ai_commentary(ball_id, match_id, payload))

            for ev in settled_events:
                await ws_manager.broadcast(match_id, {"type": "prediction_settled", "data": ev})


live_feed = LiveCricketFeedIngestor()
