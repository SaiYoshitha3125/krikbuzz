# Krikbuzz Live — Immersive AI Cricket Match Centre

**Krikbuzz Live** is a real-time, sports-broadcast cricket match platform featuring an animated isometric 3D stadium (Three.js + React Three Fiber + Drei with a 2.5D fallback), live ball-by-ball WebSocket streaming, over-by-over fan predictions, a live leaderboard, AI-moderated fan chat, and database-grounded AI Match Intelligence.

---

## Architecture

```mermaid
flowchart LR
    Browser["React + Vite + Three.js Frontend"] -->|REST /api/*| Nginx["Nginx Reverse Proxy"]
    Browser -->|WebSocket /ws?matchId=demo&since=seq| Nginx
    Nginx --> Backend["FastAPI Async Backend"]
    Backend -->|Async SQLAlchemy Pool| Postgres[("PostgreSQL 16")]
    Backend -->|Pub/Sub & Rate Limiting| Redis[("Redis 7")]
    Backend -->|Async Non-Blocking Tasks| AI["Gemini / Groq / OpenRouter (DB-Grounded)"]
```

### Key Scalability & Reliability Design
- **Race-Free WebSocket Replay + Live Handoff**: `/ws?matchId=demo&since={seq}` subscribes to the match pub/sub channel *before* querying missed balls (`seq > since`), then deduplicates any buffered live events with `seq <= last_sent_seq`.
- **Non-Blocking AI Pipeline**: Ball deliveries are persisted and broadcast immediately; AI commentary enrichment runs asynchronously in a background task.
- **Horizontal Fanout**: Redis Pub/Sub (`match:{match_id}:events`) allows multiple backend workers/instances to broadcast to all connected WebSocket clients.
- **Relational Integrity**: Unique constraints on `(match_id, seq)` for balls, `(user_id, match_id, innings_number, over_number)` for predictions, and composite indexes on `(match_id, seq)` and `(match_id, points)`.

---

## Quick Start

### Option 1: Docker Compose (Recommended)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost`
- Backend API & Docs: `http://localhost:8000/docs`

### Option 2: Local Development

**Backend**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
*(Uses async SQLite `krikbuzz.db` and in-process pub/sub automatically if PostgreSQL/Redis are not configured.)*

**Frontend**
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | Async SQLAlchemy URL (`postgresql+asyncpg://...` or `sqlite+aiosqlite:///./krikbuzz.db`) | `sqlite+aiosqlite:///./krikbuzz.db` |
| `REDIS_URL` | Redis connection URL for pub/sub & rate limiting | `redis://localhost:6379/0` |
| `JWT_SECRET` | Secret key for signing JWT access tokens | `krikbuzz-dev-secret-key-change-me` |
| `DEMO_TICK_SECONDS` | Interval between automatic demo deliveries | `3.0` |
| `AI_PROVIDER` | `gemini`, `groq`, or `openrouter` | `gemini` |
| `GEMINI_API_KEY` | Optional Gemini API key (grounded local fallback used if unset) | `""` |
| `GROQ_API_KEY` | Optional Groq API key | `""` |
| `OPENROUTER_API_KEY` | Optional OpenRouter API key | `""` |

---

## API Contract

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health status of database, Redis, and AI provider |
| `POST` | `/api/auth/signup` | Register user (Argon2 password hash + JWT) |
| `POST` | `/api/auth/login` | Authenticate user and return JWT |
| `GET` | `/api/matches` | List matches and innings summaries |
| `GET` | `/api/matches/{id}` | Full live match snapshot (scorecard, partnership, batsmen, bowlers) |
| `GET` | `/api/matches/{id}/balls?since={seq}` | Retrieve balls with `seq > since` in ascending order |
| `GET` | `/api/matches/{id}/leaderboard` | Live prediction leaderboard |
| `POST` | `/api/matches/{id}/predictions` | Submit over prediction (`0-5`, `6-10`, `11+`) |
| `POST` | `/api/matches/{id}/chat` | Post fan chat message or emoji reaction (rate-limited + moderated) |
| `POST` | `/api/matches/{id}/ask` | Ask the Match AI assistant grounded in database records |
| `POST` | `/api/matches/{id}/simulate` | Trigger simulated delivery (`auto`, `0`, `1`, `2`, `4`, `6`, `W`, `WD`, `NB`) |
| `WS` | `/ws?matchId=demo&since=0` | Real-time ball, chat, reaction, AI commentary & settlement stream |

---

## Testing & Load-Test Results

### Integration Tests (`pytest -v`)
```bash
cd backend
pytest -v
```
Verified end-to-end API flow (`test_full_api_flow`): health, signup/login, match listing, `balls?since=`, `simulate`, prediction uniqueness (`409` on duplicate), leaderboard, AI chat moderation (`400` on toxic message), and DB-grounded `ask`.

### 50-Client Concurrent WebSocket Load Test (`tests/load_test_ws.py`)
Measured against a live `uvicorn app.main:app` instance with 50 simultaneous WebSocket clients connected to `/ws?matchId=demo&since=0` and 5 live ball broadcasts:

| Metric | Measured Value |
|---|---|
| Concurrent WebSocket Clients | **50** |
| Successfully Connected | **50 (100%)** |
| Connection Errors | **0** |
| Clients Receiving 100% of Broadcasts | **50 / 50 (100%)** |
| Duplicate Deliveries | **0** |
| End-to-End Delivery Latency (min) | **20.71 ms** |
| End-to-End Delivery Latency (p50) | **27.87 ms** |
| End-to-End Delivery Latency (p95) | **63.35 ms** |
| End-to-End Delivery Latency (max) | **64.14 ms** |
