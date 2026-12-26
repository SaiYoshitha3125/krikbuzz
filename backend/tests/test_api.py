import asyncio
import pytest
from httpx import ASGITransport, AsyncClient

from app.database import init_db
from app.main import app
from app.redis_client import redis_bus
from app.simulator import seed_demo_data


@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.mark.asyncio
async def test_full_api_flow():
    await init_db()
    await redis_bus.connect()
    await seed_demo_data()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health
        h = await client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["database"] == "connected"

        # 2. Signup & Login
        su = await client.post(
            "/api/auth/signup",
            json={
                "username": "TestFan99",
                "email": "testfan99@example.com",
                "password": "password123",
                "favorite_team": "IND",
            },
        )
        assert su.status_code in (201, 409)
        li = await client.post(
            "/api/auth/login",
            json={"username_or_email": "TestFan99", "password": "password123"},
        )
        assert li.status_code == 200
        token = li.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Matches & Balls with since
        matches = await client.get("/api/matches")
        assert matches.status_code == 200
        assert any(m["id"] == "demo" for m in matches.json())

        balls_all = await client.get("/api/matches/demo/balls?since=0")
        assert balls_all.status_code == 200
        balls_data = balls_all.json()
        assert len(balls_data) >= 18
        seqs = [b["seq"] for b in balls_data]
        assert seqs == sorted(seqs)

        last_seq = seqs[-1]
        balls_since = await client.get(f"/api/matches/demo/balls?since={last_seq}")
        assert balls_since.status_code == 200
        assert balls_since.json() == []

        # 4. Simulate ball
        sim = await client.post("/api/matches/demo/simulate", json={"count": 1, "outcome": "6"})
        assert sim.status_code == 200
        new_ball = sim.json()["balls"][0]
        assert new_ball["seq"] == last_seq + 1
        assert new_ball["is_six"] is True

        # 5. Prediction & uniqueness
        snap = await client.get("/api/matches/demo")
        assert snap.status_code == 200
        inn = snap.json()["current_innings"]
        target_over = (inn["legal_balls"] // 6) + 2

        pred = await client.post(
            "/api/matches/demo/predictions",
            headers=headers,
            json={
                "innings_number": inn["innings_number"],
                "over_number": target_over,
                "predicted_bucket": "6-10",
            },
        )
        assert pred.status_code == 201

        dup = await client.post(
            "/api/matches/demo/predictions",
            headers=headers,
            json={
                "innings_number": inn["innings_number"],
                "over_number": target_over,
                "predicted_bucket": "11+",
            },
        )
        assert dup.status_code == 409

        # 6. Leaderboard
        lb = await client.get("/api/matches/demo/leaderboard")
        assert lb.status_code == 200
        assert len(lb.json()) >= 1

        # 7. Fan Chat & Moderation
        chat_ok = await client.post(
            "/api/matches/demo/chat",
            headers=headers,
            json={"message": "What a six! Go India!", "team_tag": "IND"},
        )
        assert chat_ok.status_code == 201

        chat_bad = await client.post(
            "/api/matches/demo/chat",
            headers=headers,
            json={"message": "This match is rigged and stupid!", "team_tag": "IND"},
        )
        assert chat_bad.status_code == 400

        # 8. Ask the Match
        ask = await client.post(
            "/api/matches/demo/ask",
            json={"question": "Who is the top scorer right now?"},
        )
        assert ask.status_code == 200
        assert "answer" in ask.json()
        assert "grounded_facts" in ask.json()

    await redis_bus.close()
