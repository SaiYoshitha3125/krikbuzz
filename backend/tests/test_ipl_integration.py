import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.ai_service import ai_service
from app.database import AsyncSessionLocal, init_db
from app.live_feed import CricketDataService, live_feed, settings as live_feed_settings
from app.main import app
from app.models import Ball, Innings, Match
from app.redis_client import redis_bus
from app.simulator import seed_demo_data


@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


def _sample_cricapi_responses():
    """Return mocked CricAPI payloads for live, upcoming, completed IPL matches + non-IPL match."""
    live_id = "ipl-live-001"
    upcoming_id = "ipl-up-002"
    completed_id = "ipl-done-003"

    current_matches = {
        "status": "success",
        "data": [
            {
                "id": live_id,
                "name": "Mumbai Indians vs Chennai Super Kings, 12th Match, IPL 2026",
                "series": "Indian Premier League 2026",
                "matchType": "t20",
                "status": "Mumbai Indians need 24 runs in 18 balls",
                "venue": "Wankhede Stadium, Mumbai",
                "date": "2026-04-10",
                "dateTimeGMT": "2026-04-10T14:00:00Z",
                "teams": ["Mumbai Indians", "Chennai Super Kings"],
                "teamInfo": [
                    {"name": "Mumbai Indians", "shortname": "MI", "img": "https://cdn.example.com/mi.png"},
                    {"name": "Chennai Super Kings", "shortname": "CSK", "img": "https://cdn.example.com/csk.png"},
                ],
                "score": [
                    {"r": 185, "w": 5, "o": 20, "inning": "Chennai Super Kings Inning 1"},
                    {"r": 162, "w": 4, "o": 17.0, "inning": "Mumbai Indians Inning 2"},
                ],
                "matchStarted": True,
                "matchEnded": False,
            },
            {
                "id": upcoming_id,
                "name": "Royal Challengers Bengaluru vs Kolkata Knight Riders, 13th Match, IPL 2026",
                "series": "Indian Premier League 2026",
                "matchType": "t20",
                "status": "Match starts at 19:30 IST",
                "venue": "M.Chinnaswamy Stadium, Bengaluru",
                "date": "2026-04-11",
                "dateTimeGMT": "2026-04-11T14:00:00Z",
                "teams": ["Royal Challengers Bengaluru", "Kolkata Knight Riders"],
                "teamInfo": [
                    {"name": "Royal Challengers Bengaluru", "shortname": "RCB", "img": "https://cdn.example.com/rcb.png"},
                    {"name": "Kolkata Knight Riders", "shortname": "KKR", "img": "https://cdn.example.com/kkr.png"},
                ],
                "score": [],
                "matchStarted": False,
                "matchEnded": False,
            },
            {
                "id": completed_id,
                "name": "Gujarat Titans vs Rajasthan Royals, 11th Match, IPL 2026",
                "series": "Indian Premier League 2026",
                "matchType": "t20",
                "status": "Gujarat Titans won by 6 wickets",
                "venue": "Narendra Modi Stadium, Ahmedabad",
                "date": "2026-04-09",
                "dateTimeGMT": "2026-04-09T14:00:00Z",
                "teams": ["Gujarat Titans", "Rajasthan Royals"],
                "teamInfo": [
                    {"name": "Gujarat Titans", "shortname": "GT", "img": "https://cdn.example.com/gt.png"},
                    {"name": "Rajasthan Royals", "shortname": "RR", "img": "https://cdn.example.com/rr.png"},
                ],
                "score": [
                    {"r": 170, "w": 7, "o": 20, "inning": "Rajasthan Royals Inning 1"},
                    {"r": 171, "w": 4, "o": 18.4, "inning": "Gujarat Titans Inning 2"},
                ],
                "matchStarted": True,
                "matchEnded": True,
            },
            {
                "id": "non-ipl-999",
                "name": "County Championship Match",
                "series": "English County",
                "matchType": "test",
                "status": "Day 2",
                "teams": ["Surrey", "Kent"],
                "matchStarted": True,
                "matchEnded": False,
            },
        ],
    }

    scorecard_live = {
        "status": "success",
        "data": {
            "scorecard": [
                {"batting": [], "bowling": []},
                {
                    "batting": [
                        {
                            "batsman": {"name": "Rohit Sharma"},
                            "r": 72,
                            "b": 44,
                            "4s": 7,
                            "6s": 4,
                            "sr": 163.6,
                            "dismissal-text": "not out",
                        },
                        {
                            "batsman": {"name": "Suryakumar Yadav"},
                            "r": 48,
                            "b": 26,
                            "4s": 5,
                            "6s": 2,
                            "sr": 184.6,
                            "dismissal-text": "c Jadeja b Pathirana",
                        },
                    ],
                    "bowling": [
                        {
                            "bowler": {"name": "Matheesha Pathirana"},
                            "o": "3.0",
                            "m": 0,
                            "r": 28,
                            "w": 2,
                            "eco": 9.33,
                        }
                    ],
                },
            ]
        },
    }

    bbb_live_initial = {
        "status": "success",
        "data": {
            "bbb": [
                {
                    "inning": 2,
                    "over": 16,
                    "ball": 1,
                    "runs": 4,
                    "extras": 0,
                    "batsman": {"name": "Rohit Sharma"},
                    "bowler": {"name": "Matheesha Pathirana"},
                    "commentary": "Cracked through cover for four!",
                },
                {
                    "inning": 2,
                    "over": 16,
                    "ball": 2,
                    "runs": 6,
                    "extras": 0,
                    "batsman": {"name": "Rohit Sharma"},
                    "bowler": {"name": "Matheesha Pathirana"},
                    "commentary": "Launched over deep mid-wicket for six!",
                },
            ]
        },
    }

    return {
        "live_id": live_id,
        "upcoming_id": upcoming_id,
        "completed_id": completed_id,
        "currentMatches": current_matches,
        "scorecard_live": scorecard_live,
        "bbb_live_initial": bbb_live_initial,
    }


_RealAsyncClient = httpx.AsyncClient


def _make_mock_async_client(handler):
    transport = httpx.MockTransport(handler)

    class _ClientWrapper:
        def __init__(self, *args, **kwargs):
            self._client: httpx.AsyncClient | None = None

        async def __aenter__(self):
            self._client = _RealAsyncClient(transport=transport)
            return self._client

        async def __aexit__(self, exc_type, exc, tb):
            if self._client is not None:
                await self._client.aclose()

    return _ClientWrapper


async def _cleanup_test_matches(match_ids: list[str]) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(delete(Ball).where(Ball.match_id.in_(match_ids)))
        await db.execute(delete(Innings).where(Innings.match_id.in_(match_ids)))
        await db.execute(delete(Match).where(Match.id.in_(match_ids)))
        await db.commit()


@pytest.mark.asyncio
async def test_ipl_fixtures_ingestion_dedup_and_status():
    await init_db()
    await redis_bus.connect()
    await seed_demo_data()
    test_match_ids = ["live-ipl-live-001", "live-ipl-up-002", "live-ipl-done-003"]
    await _cleanup_test_matches(test_match_ids)

    fixtures_data = _sample_cricapi_responses()
    bbb_payload = fixtures_data["bbb_live_initial"]

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        match_id_param = request.url.params.get("id")
        if path.endswith("/currentMatches"):
            return httpx.Response(200, json=fixtures_data["currentMatches"])
        if path.endswith("/match_scorecard"):
            if match_id_param == fixtures_data["live_id"]:
                return httpx.Response(200, json=fixtures_data["scorecard_live"])
            return httpx.Response(200, json={"status": "success", "data": {"scorecard": []}})
        if path.endswith("/match_bbb"):
            if match_id_param == fixtures_data["live_id"]:
                return httpx.Response(200, json=bbb_payload)
            return httpx.Response(200, json={"status": "success", "data": {"bbb": []}})
        return httpx.Response(404, json={"status": "failure", "reason": "Not found"})

    service = CricketDataService()
    orig_key = live_feed_settings.cricapi_key
    orig_series = live_feed_settings.ipl_series_id
    orig_ext = live_feed_settings.live_match_external_id
    live_feed_settings.cricapi_key = "test-cricapi-key"
    live_feed_settings.ipl_series_id = ""
    live_feed_settings.live_match_external_id = ""

    # Mirror service into global live_feed for router inspection
    live_feed._match_health.clear()
    live_feed.consecutive_failures = 0
    live_feed.rate_limited = False
    live_feed.last_success_at = None
    live_feed.last_error = None

    try:
        with (
            patch("app.live_feed.httpx.AsyncClient", _make_mock_async_client(handler)),
            patch("app.live_feed.ws_manager.broadcast", new_callable=AsyncMock) as mock_broadcast,
        ):
            await live_feed.poll_once()

            # 1. Verify feed health is LIVE
            health = live_feed.get_feed_health()
            assert health["enabled"] is True
            assert health["provider_status"] == "LIVE"
            assert health["rate_limited"] is False
            assert health["last_updated_at"] is not None

            # 2. Verify live, upcoming, completed matches & non-IPL filtering via REST API
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                m_res = await client.get("/api/matches")
                assert m_res.status_code == 200
                matches = {m["id"]: m for m in m_res.json()}

                assert "demo" in matches
                assert "live-ipl-live-001" in matches
                assert "live-ipl-up-002" in matches
                assert "live-ipl-done-003" in matches
                assert "live-non-ipl-999" not in matches

                live_m = matches["live-ipl-live-001"]
                assert live_m["status"] == "live"
                assert live_m["data_source"] == "ipl_live"
                assert live_m["provider_status"] == "LIVE"
                assert live_m["team_a_logo"] == "https://cdn.example.com/mi.png"
                assert live_m["team_b_logo"] == "https://cdn.example.com/csk.png"

                up_m = matches["live-ipl-up-002"]
                assert up_m["status"] == "upcoming"
                assert up_m["data_source"] == "ipl_live"

                done_m = matches["live-ipl-done-003"]
                assert done_m["status"] == "completed"
                assert done_m["result_summary"] == "Gujarat Titans won by 6 wickets"

                # Snapshot for live match has scorecard + balls
                snap_live = await client.get("/api/matches/live-ipl-live-001")
                assert snap_live.status_code == 200
                snap_json = snap_live.json()
                assert snap_json["data_source"] == "ipl_live"
                assert snap_json["provider_status"] == "LIVE"
                assert snap_json["data_availability"]["scorecard_available"] is True
                assert snap_json["data_availability"]["ball_by_ball_available"] is True
                assert len(snap_json["recent_balls"]) == 2

                # Snapshot for upcoming match explicitly reports unavailable stats
                snap_up = await client.get("/api/matches/live-ipl-up-002")
                assert snap_up.status_code == 200
                up_json = snap_up.json()
                assert up_json["batsmen"] == []
                assert up_json["bowlers"] == []
                assert up_json["data_availability"]["scorecard_available"] is False
                assert up_json["data_availability"]["ball_by_ball_available"] is False
                assert "not started" in (up_json["data_availability"]["message"] or "").lower()

                # AI Ask on upcoming match with unavailable stats never fabricates
                ask_res = await client.post(
                    "/api/matches/live-ipl-up-002/ask",
                    json={"question": "Who is the top scorer?"},
                )
                assert ask_res.status_code == 200
                ask_answer = ask_res.json()["answer"].lower()
                assert (
                    "not available" in ask_answer
                    or "unavailable" in ask_answer
                    or "not started" in ask_answer
                )

            # 3. Verify duplicate seq prevention on re-poll with identical deliveries
            ball_broadcasts = [
                c for c in mock_broadcast.call_args_list if c.args[1].get("type") == "ball"
            ]
            assert len(ball_broadcasts) == 2

            await live_feed.poll_once()
            ball_broadcasts_after_dup = [
                c for c in mock_broadcast.call_args_list if c.args[1].get("type") == "ball"
            ]
            assert len(ball_broadcasts_after_dup) == 2

            async with AsyncSessionLocal() as db:
                b_res = await db.execute(
                    select(Ball).where(Ball.match_id == "live-ipl-live-001").order_by(Ball.seq.asc())
                )
                balls = list(b_res.scalars().all())
                assert [b.seq for b in balls] == [1, 2]

            # 4. Append a 3rd delivery and verify monotonic seq = 3 + since=2 replay
            bbb_payload = {
                "status": "success",
                "data": {
                    "bbb": [
                        *fixtures_data["bbb_live_initial"]["data"]["bbb"],
                        {
                            "inning": 2,
                            "over": 16,
                            "ball": 3,
                            "runs": 1,
                            "extras": 0,
                            "batsman": {"name": "Rohit Sharma"},
                            "bowler": {"name": "Matheesha Pathirana"},
                            "commentary": "Single to long-on.",
                        },
                    ]
                },
            }
            await live_feed.poll_once()
            ball_broadcasts_after_third = [
                c for c in mock_broadcast.call_args_list if c.args[1].get("type") == "ball"
            ]
            assert len(ball_broadcasts_after_third) == 3

            async with AsyncClient(transport=transport, base_url="http://test") as client:
                replay = await client.get("/api/matches/live-ipl-live-001/balls?since=2")
                assert replay.status_code == 200
                replay_balls = replay.json()
                assert len(replay_balls) == 1
                assert replay_balls[0]["seq"] == 3
    finally:
        live_feed_settings.cricapi_key = orig_key
        live_feed_settings.ipl_series_id = orig_series
        live_feed_settings.live_match_external_id = orig_ext
        await _cleanup_test_matches(test_match_ids)
        await redis_bus.close()


@pytest.mark.asyncio
async def test_rate_limit_timeout_resilience_and_demo_independence():
    await init_db()
    await redis_bus.connect()
    await seed_demo_data()

    orig_key = live_feed_settings.cricapi_key
    live_feed_settings.cricapi_key = "test-cricapi-key"

    # Seed a known match health entry to test LIVE -> DELAYED -> DATA UNAVAILABLE transitions
    now = datetime.now(timezone.utc)
    live_feed._match_health["live-ipl-test"] = {
        "data_source": "ipl_live",
        "provider_status": "LIVE",
        "last_updated_at": now.isoformat(),
        "scorecard_available": False,
        "ball_by_ball_available": False,
        "_failures": 0,
        "_rate_limited": False,
    }
    live_feed.last_success_at = now
    live_feed.consecutive_failures = 0
    live_feed.rate_limited = False

    try:
        # 1. Timeout resilience: 1st failure transitions LIVE -> DELAYED without raising
        def timeout_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("Simulated CricAPI timeout", request=request)

        with patch("app.live_feed.httpx.AsyncClient", _make_mock_async_client(timeout_handler)):
            await live_feed.poll_once()

        assert live_feed.consecutive_failures == 1
        assert live_feed.get_feed_health()["provider_status"] == "DELAYED"
        assert live_feed.get_match_metadata_sync("live-ipl-test")["provider_status"] == "DELAYED"

        # Stale timestamp also yields DELAYED even with 0 failures
        stale_status = live_feed._compute_provider_status(
            last_success=now - timedelta(seconds=live_feed_settings.live_feed_stale_seconds + 10),
            failures=0,
            rate_limited=False,
        )
        assert stale_status == "DELAYED"

        # 2. HTTP 429 Rate Limit transitions immediately to DATA UNAVAILABLE
        def rate_limit_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, json={"status": "failure", "reason": "Rate limit exceeded"})

        with patch("app.live_feed.httpx.AsyncClient", _make_mock_async_client(rate_limit_handler)):
            await live_feed.poll_once()

        assert live_feed.rate_limited is True
        assert live_feed.get_feed_health()["provider_status"] == "DATA UNAVAILABLE"
        assert live_feed.get_match_metadata_sync("live-ipl-test")["provider_status"] == "DATA UNAVAILABLE"

        # 3. Demo mode remains 100% independent & LIVE even while CricAPI is DATA UNAVAILABLE
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            health = await client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["live_feed_health"]["provider_status"] == "DATA UNAVAILABLE"

            demo_snap = await client.get("/api/matches/demo")
            assert demo_snap.status_code == 200
            demo_json = demo_snap.json()
            assert demo_json["data_source"] == "demo"
            assert demo_json["provider_status"] == "LIVE"
            assert demo_json["data_availability"]["scorecard_available"] is True

            sim = await client.post("/api/matches/demo/simulate", json={"count": 1, "outcome": "4"})
            assert sim.status_code == 200
            assert sim.json()["simulated"] == 1
    finally:
        live_feed_settings.cricapi_key = orig_key
        live_feed._match_health.clear()
        live_feed.consecutive_failures = 0
        live_feed.rate_limited = False
        live_feed.last_success_at = None
        live_feed.last_error = None
        await redis_bus.close()
