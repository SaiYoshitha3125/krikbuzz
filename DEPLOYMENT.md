# Krikbuzz Live — Production Deployment Guide

This guide covers deploying **Krikbuzz Live** using:
- **Frontend**: Vercel (`frontend/`)
- **Backend**: Render Docker Web Service (`backend/Dockerfile`)
- **Database**: Render Managed PostgreSQL (`asyncpg`)
- **Cache & Pub/Sub**: Render Key Value (Redis-compatible)
- **AI**: Gemini API (`AI_PROVIDER=gemini`)
- **Cricket Data**: CricketData.org / CricAPI (optional)

---

## 1. Backend Deployment — Render (Docker + PostgreSQL + Key Value)

A ready-to-use Render Blueprint is included at [`render.yaml`](./render.yaml).

### Option A: Blueprint (Recommended)
1. Push your repository to GitHub (`https://github.com/SaiYoshitha3125/krikbuzz`).
2. In the Render Dashboard, click **New → Blueprint** and connect the repository.
3. Render automatically provisions:
   - `krikbuzz-db` (Managed PostgreSQL)
   - `krikbuzz-redis` (Render Key Value)
   - `krikbuzz-backend` (Docker Web Service from `backend/Dockerfile`)
4. Provide the non-synced secret/env values when prompted:
   - `GEMINI_API_KEY` (optional; falls back to DB-grounded deterministic AI if unset)
   - `CRICAPI_KEY`, `IPL_SERIES_ID`, `LIVE_MATCH_EXTERNAL_ID` (optional for real IPL feeds)
   - `CORS_ORIGINS` (set to your Vercel URL, e.g. `https://krikbuzz-live.vercel.app`)

### Option B: Manual Render Setup
1. **Create PostgreSQL**: Render Dashboard → **New → PostgreSQL** (`krikbuzz-db`). Copy the **Internal Database URL**.
   > Note: `backend/app/config.py` automatically normalizes `postgres://` and `postgresql://` URLs to `postgresql+asyncpg://`.
2. **Create Key Value (Redis)**: Render Dashboard → **New → Key Value** (`krikbuzz-redis`). Copy the **Internal Redis URL**.
3. **Create Docker Web Service**:
   - Root Directory: `backend`
   - Runtime: **Docker** (`backend/Dockerfile`)
   - Health Check Path: `/api/health`
   - `Dockerfile` listens on `0.0.0.0` using Render's injected `$PORT` with graceful shutdown (`--timeout-graceful-shutdown 30`).

### Required Backend Environment Variables

| Variable | Required | Example / Default | Notes |
|---|---|---|---|
| `ENVIRONMENT` | Yes | `production` | Enables strict startup validation & admin-only `/simulate` |
| `DATABASE_URL` | Yes | `postgresql+asyncpg://...` | Must be PostgreSQL in production (SQLite is rejected) |
| `REDIS_URL` | Yes | `redis://...` | Required for pub/sub, rate limiting & singleton leader lock |
| `JWT_SECRET` | Yes | 32+ char random string | Must not be the default dev secret |
| `CORS_ORIGINS` | Yes | `https://your-app.vercel.app` | Comma-separated origins; `*` is rejected in production |
| `DEMO_TICK_SECONDS` | Yes | `3` | Interval for the singleton demo match ticker |
| `AI_PROVIDER` | No | `gemini` | `gemini`, `groq`, or `openrouter` |
| `GEMINI_API_KEY` | No | `AIza...` | Used for AI commentary & Ask the Match |
| `CRICAPI_KEY` | No | `...` | Optional CricketData.org API key |
| `IPL_SERIES_ID` | No | `...` | Optional IPL series UUID |
| `LIVE_MATCH_EXTERNAL_ID` | No | `...` | Optional specific match UUID |
| `LIVE_FEED_POLL_SECONDS` | No | `10` | Polling interval for external cricket API |
| `LIVE_FEED_CACHE_TTL_SECONDS` | No | `30` | Redis cache TTL for fixtures & scorecards |
| `LIVE_FEED_STALE_SECONDS` | No | `120` | Threshold before `provider_status` switches to `DELAYED` |

---

## 2. Frontend Deployment — Vercel

[`frontend/vercel.json`](./frontend/vercel.json) is preconfigured with SPA fallback rewrites (`/(.*) -> /index.html`).

1. In Vercel Dashboard, click **Add New → Project** and import `SaiYoshitha3125/krikbuzz`.
2. Set **Root Directory** to `frontend`.
3. Verify build settings:
   - **Framework Preset**: Vite
   - **Install Command**: `npm install`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
4. Add **Environment Variables**:
   - `VITE_API_URL` = `https://<your-render-backend>.onrender.com`
   - `VITE_WS_URL` = `wss://<your-render-backend>.onrender.com`
5. Deploy! Once deployed, copy the Vercel domain (e.g. `https://krikbuzz-live.vercel.app`) and set `CORS_ORIGINS` on Render to that exact origin (no trailing slash).

---

## 3. Database Initialization & Migrations

- On startup, `init_db()` runs `Base.metadata.create_all` idempotently (creates missing tables/indexes without dropping or resetting existing production data).
- `seed_demo_data()` checks if `Match(id="demo")` already exists before seeding, so redeployments preserve all users, predictions, chat messages, and leaderboard scores.

---

## 4. Singleton Simulator & Multi-Instance Safety

- Background tasks (`_demo_ticker` and `_live_feed_poller`) acquire a Redis distributed lease lock (`krikbuzz:leader:demo_ticker` / `krikbuzz:leader:live_feed_poller`) in [`redis_client.py`](./backend/app/redis_client.py).
- Only **one** backend instance generates demo deliveries or polls CricAPI at a time, while Redis Pub/Sub (`match:{match_id}:events`) fans out events to all connected WebSocket clients across instances.

---

## 5. Production Verification & Load Testing

After deploying both Vercel and Render, verify against your **live URLs**:

```bash
# 1. Health check
curl https://<your-render-backend>.onrender.com/api/health

# 2. Matches & balls
curl https://<your-render-backend>.onrender.com/api/matches
curl "https://<your-render-backend>.onrender.com/api/matches/demo/balls?since=0"

# 3. Run 50-client WebSocket load test against deployed backend
cd backend
python -c "import asyncio; from tests.load_test_ws import run_load_test; asyncio.run(run_load_test('https://<your-render-backend>.onrender.com', 'wss://<your-render-backend>.onrender.com', 50, 5))"
```

---

## 6. Troubleshooting

- **CORS errors in browser**: Ensure `CORS_ORIGINS` on Render matches the exact Vercel origin (`https://...vercel.app`) with no trailing slash.
- **WebSocket fails to connect**: Verify `VITE_WS_URL` uses `wss://` (not `ws://`) on HTTPS Vercel deployments, and redeploy Vercel after changing `VITE_*` env vars.
- **Startup crash in production**: Check Render logs—`validate_production()` intentionally fails fast if `DATABASE_URL` is SQLite, `JWT_SECRET` is weak/default, or `CORS_ORIGINS` is `*`.
- **`/api/matches/demo/simulate` returns 403**: In `ENVIRONMENT=production`, manual simulation requires an `admin` JWT; the automatic 3-second demo ticker still runs continuously in the background.

---

## 7. Final Deployment Checklist

- [ ] Render PostgreSQL (`krikbuzz-db`) running and linked via `DATABASE_URL`
- [ ] Render Key Value (`krikbuzz-redis`) running and linked via `REDIS_URL`
- [ ] Render Docker service (`krikbuzz-backend`) healthy at `/api/health`
- [ ] `ENVIRONMENT=production`, strong `JWT_SECRET`, and explicit `CORS_ORIGINS` set on Render
- [ ] Vercel (`frontend/`) deployed with `VITE_API_URL` (`https://...`) and `VITE_WS_URL` (`wss://...`)
- [ ] Live WebSocket streaming (`/ws?matchId=demo&since=0`) and 3D stadium verified in browser
- [ ] 50-client WebSocket load test executed against the deployed Render URL
