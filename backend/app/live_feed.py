import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models import Ball, Innings, Match
from app.redis_client import redis_bus
from app.scoring import format_overs
from app.simulator import _enrich_ai_commentary, _settle_over_predictions
from app.ws_manager import ball_to_dict, ws_manager

logger = logging.getLogger("krikbuzz.live_feed")
settings = get_settings()

CRICAPI_BASE = "https://api.cricapi.com/v1"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _overs_to_legal_balls(overs_val: Any) -> int:
    """Convert cricket overs notation (e.g., 19.4 -> 118 legal balls) safely."""
    try:
        s = str(overs_val).strip()
        if not s:
            return 0
        if "." in s:
            whole_str, part_str = s.split(".", 1)
            whole = int(whole_str or 0)
            part = int(part_str[:1] or 0)
            return max(0, whole * 6 + min(part, 5))
        return max(0, int(float(s)) * 6)
    except Exception:
        return 0


def _is_ipl_match(m: dict[str, Any]) -> bool:
    """Return True if a CricAPI match dict belongs to IPL or matches configured external ID."""
    if settings.live_match_external_id and m.get("id") == settings.live_match_external_id:
        return True
    haystack = " ".join(
        str(m.get(k) or "") for k in ("name", "series", "series_id", "matchType")
    ).lower()
    return "ipl" in haystack or "indian premier league" in haystack


def _map_match_status(ext_match: dict[str, Any]) -> str:
    if ext_match.get("matchEnded"):
        return "completed"
    if ext_match.get("matchStarted"):
        return "live"
    return "upcoming"


def _extract_team_details(ext_match: dict[str, Any]) -> dict[str, Any]:
    teams = ext_match.get("teams") or ["Team A", "Team B"]
    team_a = teams[0] if len(teams) > 0 else "Team A"
    team_b = teams[1] if len(teams) > 1 else "Team B"

    team_info = ext_match.get("teamInfo") or []
    info_by_name = {
        str(t.get("name", "")).lower(): t for t in team_info if isinstance(t, dict)
    }

    info_a = info_by_name.get(team_a.lower()) or (team_info[0] if len(team_info) > 0 else {})
    info_b = info_by_name.get(team_b.lower()) or (team_info[1] if len(team_info) > 1 else {})

    short_a = str(info_a.get("shortname") or team_a[:3]).upper()[:10]
    short_b = str(info_b.get("shortname") or team_b[:3]).upper()[:10]

    return {
        "team_a": team_a[:80],
        "team_a_short": short_a,
        "team_a_logo": info_a.get("img") or None,
        "team_b": team_b[:80],
        "team_b_short": short_b,
        "team_b_logo": info_b.get("img") or None,
    }


class CricketDataService:
    """Modular CricketData.org (CricAPI) service for IPL fixtures, scorecards, and ball-by-ball."""

    def __init__(self) -> None:
        self.last_error: str | None = None
        self.active_external_id: str | None = None
        self.rate_limited: bool = False
        self.consecutive_failures: int = 0
        self.last_success_at: datetime | None = None
        self.last_poll_at: datetime | None = None
        self._match_health: dict[str, dict[str, Any]] = {}

    @property
    def is_enabled(self) -> bool:
        return bool(settings.cricapi_key.strip())

    def get_feed_health(self) -> dict[str, Any]:
        if not self.is_enabled:
            return {
                "enabled": False,
                "status": "demo-simulator",
                "provider_status": "LIVE",
                "last_updated_at": None,
                "last_error": None,
                "rate_limited": False,
                "consecutive_failures": 0,
                "active_external_id": None,
            }

        provider_status = self._compute_provider_status(
            last_success=self.last_success_at,
            failures=self.consecutive_failures,
            rate_limited=self.rate_limited,
        )
        return {
            "enabled": True,
            "status": "cricapi-active" if provider_status == "LIVE" else provider_status.lower().replace(" ", "-"),
            "provider_status": provider_status,
            "last_updated_at": self.last_success_at.isoformat() if self.last_success_at else None,
            "last_error": self.last_error,
            "rate_limited": self.rate_limited,
            "consecutive_failures": self.consecutive_failures,
            "active_external_id": self.active_external_id,
        }

    def _compute_provider_status(
        self,
        last_success: datetime | None,
        failures: int,
        rate_limited: bool,
    ) -> str:
        if rate_limited or failures >= 3:
            return "DATA UNAVAILABLE"
        if last_success is None:
            return "DATA UNAVAILABLE" if failures > 0 else "DELAYED"
        age_seconds = (_utc_now() - last_success).total_seconds()
        if failures > 0 or age_seconds > settings.live_feed_stale_seconds:
            if age_seconds > settings.live_feed_stale_seconds * 3:
                return "DATA UNAVAILABLE"
            return "DELAYED"
        return "LIVE"

    def get_match_metadata_sync(self, match_id: str) -> dict[str, Any]:
        if match_id == "demo":
            return {
                "data_source": "demo",
                "provider_status": "LIVE",
                "last_updated_at": _utc_now().isoformat(),
                "team_a_logo": None,
                "team_b_logo": None,
                "start_time": None,
                "result_summary": None,
                "scorecard_available": True,
                "ball_by_ball_available": True,
                "availability_message": None,
            }

        meta = self._match_health.get(match_id)
        if meta:
            last_upd = meta.get("last_updated_at")
            last_dt = None
            if isinstance(last_upd, str):
                try:
                    last_dt = datetime.fromisoformat(last_upd)
                except ValueError:
                    last_dt = None
            computed_status = self._compute_provider_status(
                last_success=last_dt,
                failures=int(meta.get("_failures", 0)),
                rate_limited=bool(meta.get("_rate_limited", False)),
            )
            return {
                **{k: v for k, v in meta.items() if not k.startswith("_")},
                "provider_status": computed_status,
            }

        return {
            "data_source": "ipl_live",
            "provider_status": "DATA UNAVAILABLE",
            "last_updated_at": None,
            "team_a_logo": None,
            "team_b_logo": None,
            "start_time": None,
            "result_summary": None,
            "scorecard_available": False,
            "ball_by_ball_available": False,
            "availability_message": "Live feed data not yet available for this match.",
        }

    async def get_match_metadata(self, match_id: str) -> dict[str, Any]:
        if match_id == "demo" or match_id in self._match_health:
            return self.get_match_metadata_sync(match_id)
        cached = await redis_bus.get_match_meta(match_id)
        if cached:
            self._match_health[match_id] = cached
            return self.get_match_metadata_sync(match_id)
        return self.get_match_metadata_sync(match_id)

    async def _fetch_json(
        self,
        client: httpx.AsyncClient,
        path: str,
        params: dict[str, Any],
    ) -> dict[str, Any] | None:
        try:
            resp = await client.get(
                f"{CRICAPI_BASE}/{path}",
                params={"apikey": settings.cricapi_key, **params},
            )
            if resp.status_code == 429:
                self.rate_limited = True
                self.last_error = "CricAPI rate limit exceeded (HTTP 429)"
                logger.warning("CricAPI rate limit hit on %s", path)
                return None
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "success":
                reason = str(data.get("reason") or "CricAPI returned non-success status")
                self.last_error = reason
                lower_reason = reason.lower()
                if any(w in lower_reason for w in ("limit", "blocked", "exceeded", "hits", "quota")):
                    self.rate_limited = True
                return None
            self.last_error = None
            self.rate_limited = False
            return data
        except httpx.TimeoutException:
            self.last_error = f"CricAPI request {path} timed out"
            logger.warning("CricAPI timeout on %s", path)
            return None
        except httpx.HTTPStatusError as exc:
            self.last_error = f"CricAPI HTTP {exc.response.status_code} on {path}"
            logger.warning("CricAPI HTTP error on %s: %s", path, exc)
            return None
        except Exception as exc:
            self.last_error = str(exc)
            logger.warning("CricAPI request %s failed: %s", path, exc)
            return None

    async def _fetch_ipl_fixtures(self, client: httpx.AsyncClient) -> list[dict[str, Any]] | None:
        """Fetch IPL fixtures (live, upcoming, completed) from CricAPI."""
        raw_matches: list[dict[str, Any]] = []
        any_success = False

        if settings.ipl_series_id.strip():
            series_res = await self._fetch_json(
                client, "series_info", {"id": settings.ipl_series_id.strip()}
            )
            if series_res:
                any_success = True
                series_data = series_res.get("data") or {}
                raw_matches.extend(series_data.get("matchList") or [])

        current_res = await self._fetch_json(client, "currentMatches", {"offset": 0})
        if current_res:
            any_success = True
            for m in current_res.get("data") or []:
                if _is_ipl_match(m):
                    raw_matches.append(m)

        if settings.live_match_external_id.strip():
            ext_id = settings.live_match_external_id.strip()
            if not any(m.get("id") == ext_id for m in raw_matches):
                info_res = await self._fetch_json(client, "match_info", {"id": ext_id})
                if info_res and info_res.get("data"):
                    any_success = True
                    raw_matches.append(info_res["data"])

        if not any_success:
            return None

        # Deduplicate by external id, preferring entries with more fields (e.g. score)
        by_id: dict[str, dict[str, Any]] = {}
        for m in raw_matches:
            mid = m.get("id")
            if not mid:
                continue
            existing = by_id.get(mid)
            if not existing or (m.get("score") and not existing.get("score")):
                by_id[mid] = m

        return list(by_id.values())

    def _parse_scorecard(
        self,
        scorecard_data: dict[str, Any],
        current_innings_number: int,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        """Parse CricAPI match_scorecard payload into normalized batsmen, bowlers, and innings stats."""
        innings_blocks = scorecard_data.get("scorecard") or []
        if not isinstance(innings_blocks, list) or not innings_blocks:
            return [], [], []

        idx = max(0, min(current_innings_number - 1, len(innings_blocks) - 1))
        target_block = innings_blocks[idx] if innings_blocks else {}

        batsmen: list[dict[str, Any]] = []
        for bat in target_block.get("batting") or []:
            batsman_obj = bat.get("batsman") or {}
            name = batsman_obj.get("name") or bat.get("name") or "Batter"
            dismissal = bat.get("dismissal-text") or bat.get("dismissal") or None
            is_out = bool(dismissal and str(dismissal).lower() not in ("not out", "batting", ""))
            runs = int(bat.get("r", 0) or 0)
            balls = int(bat.get("b", 0) or 0)
            sr = float(bat.get("sr", 0.0) or 0.0)
            if sr == 0.0 and balls > 0:
                sr = round((runs * 100) / balls, 1)
            batsmen.append(
                {
                    "name": name,
                    "runs": runs,
                    "balls": balls,
                    "fours": int(bat.get("4s", 0) or 0),
                    "sixes": int(bat.get("6s", 0) or 0),
                    "strike_rate": sr,
                    "is_out": is_out,
                    "dismissal": dismissal if is_out else None,
                    "on_strike": not is_out,
                }
            )

        bowlers: list[dict[str, Any]] = []
        for bowl in target_block.get("bowling") or []:
            bowler_obj = bowl.get("bowler") or {}
            name = bowler_obj.get("name") or bowl.get("name") or "Bowler"
            overs_str = str(bowl.get("o", "0.0"))
            legal_balls = _overs_to_legal_balls(overs_str)
            runs = int(bowl.get("r", 0) or 0)
            eco = float(bowl.get("eco", 0.0) or 0.0)
            if eco == 0.0 and legal_balls > 0:
                eco = round((runs * 6) / legal_balls, 2)
            bowlers.append(
                {
                    "name": name,
                    "legal_balls": legal_balls,
                    "overs": overs_str,
                    "maidens": int(bowl.get("m", 0) or 0),
                    "runs": runs,
                    "wickets": int(bowl.get("w", 0) or 0),
                    "economy": eco,
                }
            )

        return batsmen, bowlers, innings_blocks

    async def _upsert_match_and_innings(
        self,
        db: Any,
        ext_match: dict[str, Any],
        match_id: str,
        status: str,
        team_details: dict[str, Any],
    ) -> Match:
        m_res = await db.execute(select(Match).where(Match.id == match_id))
        match = m_res.scalar_one_or_none()

        title = (ext_match.get("name") or f"{team_details['team_a']} vs {team_details['team_b']}")[:160]
        tournament = (ext_match.get("series") or "Indian Premier League (IPL)")[:160]
        venue = (ext_match.get("venue") or "TBD")[:160]
        toss_info = (ext_match.get("status") or "")[:200]

        score_list = ext_match.get("score") or []
        curr_inn_num = max(1, len(score_list)) if score_list else 1

        if not match:
            match = Match(
                id=match_id,
                title=title,
                tournament=tournament,
                venue=venue,
                team_a=team_details["team_a"],
                team_a_short=team_details["team_a_short"],
                team_b=team_details["team_b"],
                team_b_short=team_details["team_b_short"],
                overs_limit=20,
                status=status,
                current_innings_number=curr_inn_num,
                toss_info=toss_info,
            )
            db.add(match)
            await db.flush()
        else:
            match.title = title
            match.venue = venue
            match.team_a = team_details["team_a"]
            match.team_a_short = team_details["team_a_short"]
            match.team_b = team_details["team_b"]
            match.team_b_short = team_details["team_b_short"]
            match.status = status
            if score_list:
                match.current_innings_number = curr_inn_num
            if toss_info:
                match.toss_info = toss_info

        # Sync innings summary from CricAPI score array when available
        first_inn_runs: int | None = None
        for idx, sc in enumerate(score_list, start=1):
            inn_res = await db.execute(
                select(Innings).where(Innings.match_id == match_id, Innings.innings_number == idx)
            )
            inn = inn_res.scalar_one_or_none()
            inn_label = str(sc.get("inning") or "")
            batting_team = (
                team_details["team_a"]
                if team_details["team_a"].lower() in inn_label.lower()
                else (
                    team_details["team_b"]
                    if team_details["team_b"].lower() in inn_label.lower()
                    else (team_details["team_a"] if idx == 1 else team_details["team_b"])
                )
            )
            bowling_team = (
                team_details["team_b"]
                if batting_team == team_details["team_a"]
                else team_details["team_a"]
            )
            runs = int(sc.get("r", 0) or 0)
            wickets = int(sc.get("w", 0) or 0)
            legal_balls = _overs_to_legal_balls(sc.get("o", 0))
            if idx == 1:
                first_inn_runs = runs

            target_runs = (first_inn_runs + 1) if (idx == 2 and first_inn_runs is not None) else None
            is_comp = status == "completed" or (idx < len(score_list))

            if not inn:
                inn = Innings(
                    match_id=match_id,
                    innings_number=idx,
                    batting_team=batting_team,
                    bowling_team=bowling_team,
                    runs=runs,
                    wickets=wickets,
                    legal_balls=legal_balls,
                    extras=0,
                    target_runs=target_runs,
                    is_completed=is_comp,
                )
                db.add(inn)
                await db.flush()
            else:
                # Only overwrite from summary if summary is ahead or no balls recorded
                if runs >= inn.runs:
                    inn.runs = runs
                if wickets >= inn.wickets:
                    inn.wickets = wickets
                if legal_balls >= inn.legal_balls:
                    inn.legal_balls = legal_balls
                if target_runs is not None:
                    inn.target_runs = target_runs
                inn.is_completed = is_comp

        return match

    async def _ingest_deliveries(
        self,
        db: Any,
        match: Match,
        team_details: dict[str, Any],
        deliveries: list[dict[str, Any]],
    ) -> tuple[list[tuple[int, dict[str, Any]]], list[dict[str, Any]]]:
        """Persist new ball-by-ball records with monotonic seq per match_id and duplicate prevention."""
        match_id = match.id
        existing_res = await db.execute(
            select(Ball).where(Ball.match_id == match_id).order_by(Ball.seq.asc())
        )
        existing_balls = list(existing_res.scalars().all())
        current_max_seq = existing_balls[-1].seq if existing_balls else 0

        seen_keys = {
            (
                b.innings_number,
                b.over_number,
                b.ball_in_over,
                b.batsman,
                b.bowler,
                b.runs_batter,
                b.runs_extras,
                b.extra_type or "",
            )
            for b in existing_balls
        }

        sorted_deliveries = sorted(
            deliveries,
            key=lambda d: (
                int(d.get("inning", 1) or 1),
                int(d.get("over", 0) or 0),
                int(d.get("ball", 0) or 0),
            ),
        )

        new_ball_events: list[tuple[int, dict[str, Any]]] = []
        settled_events: list[dict[str, Any]] = []

        for d in sorted_deliveries:
            inn_num = int(d.get("inning", 1) or 1)
            raw_over = int(d.get("over", 0) or 0)
            over_num = raw_over + 1 if raw_over >= 0 else 1
            ball_in_over = int(d.get("ball", 1) or 1)

            runs_batter = int(d.get("runs", 0) or 0)
            extras = int(d.get("extras", 0) or 0)
            extra_type = d.get("extraType") or None
            is_legal = extra_type not in ("wide", "noball", "wd", "nb")
            is_wicket = bool(d.get("wicket", False))
            is_four = runs_batter == 4
            is_six = runs_batter == 6

            batsman = ((d.get("batsman") or {}).get("name") or "Batter")[:80]
            bowler = ((d.get("bowler") or {}).get("name") or "Bowler")[:80]

            delivery_key = (
                inn_num,
                over_num,
                ball_in_over,
                batsman,
                bowler,
                runs_batter,
                extras,
                extra_type or "",
            )
            if delivery_key in seen_keys:
                continue
            seen_keys.add(delivery_key)

            current_max_seq += 1
            match.current_innings_number = inn_num

            inn_res = await db.execute(
                select(Innings).where(Innings.match_id == match_id, Innings.innings_number == inn_num)
            )
            inn = inn_res.scalar_one_or_none()
            if not inn:
                inn = Innings(
                    match_id=match_id,
                    innings_number=inn_num,
                    batting_team=team_details["team_a"] if inn_num == 1 else team_details["team_b"],
                    bowling_team=team_details["team_b"] if inn_num == 1 else team_details["team_a"],
                    runs=0,
                    wickets=0,
                    legal_balls=0,
                    extras=0,
                    is_completed=False,
                )
                db.add(inn)
                await db.flush()

            # Increment innings stats only if balls are driving the innings total
            if len(existing_balls) > 0 or inn.legal_balls == 0:
                inn.runs += runs_batter + extras
                inn.extras += extras
                if is_wicket:
                    inn.wickets += 1
                if is_legal:
                    inn.legal_balls += 1

            overs_disp = format_overs(inn.legal_balls)
            comm = d.get("commentary") or f"{bowler} to {batsman}, {runs_batter} runs."

            ball = Ball(
                match_id=match_id,
                innings_number=inn_num,
                seq=current_max_seq,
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
            try:
                async with db.begin_nested():
                    db.add(ball)
                    await db.flush()
            except IntegrityError:
                continue

            existing_balls.append(ball)

            if is_legal and inn.legal_balls % 6 == 0:
                settled_events.extend(await _settle_over_predictions(db, match_id, inn_num, over_num))

            new_ball_events.append((ball.id, ball_to_dict(ball)))

        return new_ball_events, settled_events

    async def poll_once(self) -> None:
        if not self.is_enabled:
            return

        self.last_poll_at = _utc_now()

        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0)) as client:
            fixtures = await self._fetch_ipl_fixtures(client)
            if fixtures is None:
                self.consecutive_failures += 1
                await self._mark_all_known_matches_degraded()
                return

            self.consecutive_failures = 0
            self.last_success_at = _utc_now()

            cached_fixtures_out: list[dict[str, Any]] = []
            # Prioritize live matches first, then upcoming, then completed
            status_order = {"live": 0, "upcoming": 1, "completed": 2}
            fixtures.sort(key=lambda m: status_order.get(_map_match_status(m), 3))

            for ext_match in fixtures[:12]:
                ext_id = ext_match.get("id")
                if not ext_id:
                    continue

                status = _map_match_status(ext_match)
                if status == "live" and not self.active_external_id:
                    self.active_external_id = ext_id

                match_id = f"live-{ext_id[:12]}"
                team_details = _extract_team_details(ext_match)

                deliveries: list[dict[str, Any]] = []
                scorecard_available = False
                bbb_available = False
                availability_message: str | None = None

                if status in ("live", "completed"):
                    sc_res = await self._fetch_json(client, "match_scorecard", {"id": ext_id})
                    if sc_res and sc_res.get("data"):
                        batsmen, bowlers, _ = self._parse_scorecard(
                            sc_res["data"],
                            max(1, len(ext_match.get("score") or [])),
                        )
                        if batsmen or bowlers:
                            scorecard_available = True
                            await redis_bus.set_cached_scorecard(
                                match_id,
                                {"batsmen": batsmen, "bowlers": bowlers},
                                ttl_seconds=settings.live_feed_cache_ttl_seconds,
                            )

                if status == "live":
                    bbb_res = await self._fetch_json(client, "match_bbb", {"id": ext_id})
                    if bbb_res and bbb_res.get("data"):
                        deliveries = bbb_res["data"].get("bbb") or []
                        if deliveries:
                            bbb_available = True

                if status == "upcoming":
                    availability_message = "Match has not started yet."
                elif not scorecard_available and not bbb_available:
                    availability_message = "Detailed scorecard and ball-by-ball data are unavailable from the provider."
                elif not bbb_available:
                    availability_message = "Ball-by-ball commentary is unavailable on the current provider tier."

                new_ball_events: list[tuple[int, dict[str, Any]]] = []
                settled_events: list[dict[str, Any]] = []

                async with AsyncSessionLocal() as db:
                    match = await self._upsert_match_and_innings(
                        db, ext_match, match_id, status, team_details
                    )
                    if deliveries:
                        new_ball_events, settled_events = await self._ingest_deliveries(
                            db, match, team_details, deliveries
                        )
                    await db.commit()

                now_iso = _utc_now().isoformat()
                meta = {
                    "data_source": "ipl_live",
                    "provider_status": "LIVE",
                    "last_updated_at": now_iso,
                    "team_a_logo": team_details["team_a_logo"],
                    "team_b_logo": team_details["team_b_logo"],
                    "start_time": ext_match.get("dateTimeGMT") or ext_match.get("date") or None,
                    "result_summary": ext_match.get("status") or None,
                    "scorecard_available": scorecard_available or bbb_available,
                    "ball_by_ball_available": bbb_available,
                    "availability_message": availability_message,
                    "_failures": 0,
                    "_rate_limited": False,
                }
                self._match_health[match_id] = meta
                await redis_bus.set_match_meta(match_id, meta, ttl_seconds=3600)

                cached_fixtures_out.append(
                    {
                        "id": match_id,
                        "external_id": ext_id,
                        "status": status,
                        "data_source": "ipl_live",
                        "provider_status": "LIVE",
                        "last_updated_at": now_iso,
                        **team_details,
                    }
                )

                for ball_id, payload in new_ball_events:
                    await ws_manager.broadcast(match_id, {"type": "ball", "data": payload})
                    asyncio.create_task(_enrich_ai_commentary(ball_id, match_id, payload))

                for ev in settled_events:
                    await ws_manager.broadcast(match_id, {"type": "prediction_settled", "data": ev})

            await redis_bus.set_cached_fixtures(
                cached_fixtures_out,
                ttl_seconds=settings.live_feed_cache_ttl_seconds,
            )

    async def _mark_all_known_matches_degraded(self) -> None:
        for match_id, meta in list(self._match_health.items()):
            failures = int(meta.get("_failures", 0)) + 1
            meta["_failures"] = failures
            meta["_rate_limited"] = self.rate_limited
            last_upd = meta.get("last_updated_at")
            last_dt = None
            if isinstance(last_upd, str):
                try:
                    last_dt = datetime.fromisoformat(last_upd)
                except ValueError:
                    last_dt = None
            meta["provider_status"] = self._compute_provider_status(
                last_success=last_dt,
                failures=failures,
                rate_limited=self.rate_limited,
            )
            await redis_bus.set_match_meta(match_id, meta, ttl_seconds=3600)


# Backwards-compatible alias
LiveCricketFeedIngestor = CricketDataService
live_feed = CricketDataService()
