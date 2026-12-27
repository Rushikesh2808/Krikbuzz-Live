# Krikbuzz Live

A real-time cricket match centre built with FastAPI, React, PostgreSQL and WebSockets. Follow a continuously simulated India vs Australia T20 match, predict upcoming overs, interact with other fans and explore match statistics through AI-assisted features.
Built for the India AI Open Round 2 full-stack development assignment.

**Note:** This is a cricket simulation, not a live feed of real-world matches.

## Live Demo

- **Application:** [Krikbuzz Live](https://krikbuzz-live-swart-iota.vercel.app/)
- **Backend:** [krikbuzz-live.lunafy.dev](https://krikbuzz-live.lunafy.dev)
- **API documentation:** [Swagger UI](https://krikbuzz-live.lunafy.dev/docs)
- **API health:** [Health endpoint](https://krikbuzz-live.lunafy.dev/api/health)

## Features

### Live cricket

- A continuously running T20 simulation targeting one delivery every two seconds.
- Live scores, current over, batting and bowling figures, and detailed scorecards.
- Automatic innings transitions, match results and new match cycles.
- Ball-by-ball commentary and innings highlights.

### Predictions and leaderboard

- Predict the run range of the upcoming over: `0-5`, `6-10` or `11+`.
- Earn 10 points for an exact prediction or 3 points for an adjacent range.
- View prediction history and leaderboard rankings.
- Predictions for unplayed overs are voided when an innings ends.

### Fan engagement

- User registration, login and token-based authentication.
- Real-time fan chat with rate limiting and AI moderation.
- Ask the Match: natural-language questions about recorded match statistics.

### AI features

- **Commentary:** AI selects factual commentary from allowed descriptions.
- **Ask the Match:** AI interprets questions; backend code grounds answers in stored match statistics.
- **Chat moderation:** local checks and AI classification filter messages before publication.
- **Innings highlights:** AI selects highlights from facts calculated by the application.

## Technology Stack

- **Frontend:** React, Vite, JavaScript, CSS, Lucide React.
- **Backend:** Python, FastAPI, Uvicorn, asyncio.
- **Real-time communication:** WebSockets.
- **Database:** PostgreSQL (Supabase), SQLAlchemy and Psycopg.
- **Local database option:** SQLite.
- **Authentication:** JWT and Argon2 password hashing.
- **AI:** Cloudflare Workers AI, Groq and OpenRouter; optional Gemini integration.
- **Testing:** pytest and a custom WebSocket load test.
- **Deployment:** Vercel (frontend), Lunafy (backend), Supabase (database).

## Architecture

```mermaid
flowchart TD
    U[Browser] --> F[React / Vercel]
    F <-->|REST and WebSocket| B[FastAPI / Lunafy]
    S[Cricket simulator] -->|Commit delivery| D[(Supabase PostgreSQL)]
    S -->|Publish after commit| H[In-memory event hub]
    H --> B
    B <-->|Queries and replay| D
    B --> AI[AI service]
    W[Commentary and summary workers] --> AI
    W --> D
    W --> H
    AI --> P[Cloudflare / Groq / OpenRouter / optional Gemini]
    R[Retention worker] --> D
```

The backend uses one Uvicorn worker. The simulator, match synchronization lock and WebSocket event hub are process-local.

- PostgreSQL stores match state, ordered deliveries, accounts, predictions, approved chat messages and innings summaries.
- REST endpoints provide snapshots, authentication and application actions.
- WebSockets broadcast committed deliveries and other application events.
- Background workers handle AI commentary and innings highlights separately from the simulator.
- Redis and a distributed event broker are not implemented.

## Project Structure

Selected files and directories:

```text
Krikbuzz-Live/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── auth.py
│   │   ├── cricket.py
│   │   ├── simulator.py
│   │   ├── matches.py
│   │   ├── hub.py
│   │   ├── websocket.py
│   │   ├── predictions.py
│   │   ├── prediction_engine.py
│   │   ├── chat.py
│   │   ├── moderation.py
│   │   ├── intelligence.py
│   │   ├── match_qa.py
│   │   ├── statistics.py
│   │   ├── ai_service.py
│   │   ├── commentary.py
│   │   ├── summaries.py
│   │   └── retention.py
│   ├── tests/
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── useAuth.js
│   │   └── useLiveMatch.js
│   ├── .env.example
│   └── package.json
├── lunafy_start.py
└── requirements.txt
```

## Local Setup

### Prerequisites

- Python 3.11
- Node.js and npm compatible with the project's Vite version
- Git
- AI provider credentials for AI-assisted features

### 1. Clone the repository

```powershell
git clone https://github.com/Rushikesh2808/Krikbuzz-Live.git
cd Krikbuzz-Live
```

### 2. Start the backend

Run the following from the repository root in PowerShell:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

For a fresh checkout only, copy the example environment file as shown above.
Do not overwrite an existing configured environment file.

Use a separate SQLite database for local development and set a private JWT
secret in `backend/.env`:

```dotenv
DATABASE_URL=sqlite:///./krikbuzz.db
JWT_SECRET=replace_with_a_random_secret
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```

Generate a random secret using:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Configure the required AI credentials using the environment settings below.

```powershell
python -m uvicorn app.main:app --reload
```

- Health check: http://127.0.0.1:8000/api/health
- API documentation: http://127.0.0.1:8000/docs

Do not run the local and deployed simulators against the same production
database at the same time.

### 3. Start the frontend

Open a second terminal at the repository root:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

Set `frontend/.env`:

```dotenv
VITE_API_URL=http://127.0.0.1:8000
```

```powershell
npm run dev
```

Open http://localhost:5173.

## Environment Configuration

### Backend

Use `backend/.env.example` as the configuration template.

**Database and authentication**

- `DATABASE_URL`: SQLite or PostgreSQL connection string.
- `JWT_SECRET`: private token-signing secret.
- `JWT_ALGORITHM`: token-signing algorithm.
- `ACCESS_TOKEN_EXPIRE_MINUTES`: access token expiry.
- `CORS_ORIGINS`: JSON array of allowed frontend origins.

**AI providers**

- `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_MODEL`
- `GROQ_API_KEY`, `GROQ_MODEL`
- `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`
- `GEMINI_API_KEY`, `GEMINI_MODEL` (optional)
- `AI_TIMEOUT_SECONDS`, `AI_COOLDOWN_SECONDS`

Cloudflare, Groq and OpenRouter passed connectivity checks on the deployed
backend. Gemini is retained as an optional provider, but was unavailable
from the deployment region during testing.

**Retention settings**

- `BALL_RETENTION_LIMIT=86400`
- `RETENTION_INTERVAL_SECONDS=300`
- `RETENTION_BATCH_SIZE=500`

### Frontend

- `VITE_API_URL`: public backend origin.

Never place database credentials, AI API keys or JWT secrets in frontend
environment variables. Real environment files should not be committed.

## Main API Endpoints

The demo match ID is `demo`. For exact request and response schemas,
refer to Swagger UI.

**Authentication**

- `POST /api/auth/signup`: register.
- `POST /api/auth/login`: sign in.
- `GET /api/auth/me`: current user.

**Match data**

- `GET /api/health`: health check.
- `GET /api/matches`: match state.
- `GET /api/matches/demo/scorecard`: detailed scorecard.

**Predictions and fan interaction**

- `POST /api/matches/demo/predictions`: submit a prediction.
- `GET /api/matches/demo/predictions/me`: personal prediction history.
- `GET /api/matches/demo/leaderboard`: leaderboard.
- `GET /api/matches/demo/chat`: chat history.
- `POST /api/matches/demo/chat`: send a moderated message.
- `POST /api/matches/demo/ask`: ask a match-related question.
- `GET /api/matches/demo/summaries`: innings highlights.

**WebSocket**

```text
/ws?matchId=demo&since=LAST_SEQUENCE
```

Authenticated requests require an access token in the Authorization header.

## Real-Time Delivery and Recovery

1. The simulator locks and reads the match state inside a transaction.
2. It generates a delivery with the next sequence number, persists the event
   and updates the match state.
3. Eligible predictions are settled and the transaction is committed.
4. The committed event is broadcast through the event hub.

On reconnection, the client sends its last processed delivery sequence.
The server captures the replay boundary and sends available missed deliveries
before continuing with live events. The client checks sequences to avoid
duplicate deliveries or detect gaps.

If the requested sequence is older than the retained history, the client
recovers by fetching a fresh snapshot.

## AI Reliability and Grounding

The application does not use an LLM as the source of cricket statistics.
The simulator generates the events, PostgreSQL stores them, and backend code
computes statistics from match data.

AI responses are validated against structured Pydantic schemas. Commentary
and innings highlights are constrained to provided factual candidates.
Ask the Match grounds responses in stored statistics.

When an AI provider fails, configured alternatives can be attempted.
Rate-limit cooldowns reduce repeated requests to unavailable providers.

- Live score generation continues without AI.
- Factual commentary and highlights remain available.
- Chat messages are not published if moderation cannot verify them.

These controls reduce fabricated statistics, but natural-language question
interpretation and moderation are not guaranteed to be perfect.

## Data Retention and Security

- Delivery cleanup runs periodically in batches of up to 500.
- The default threshold is 86,400 deliveries.
- Current and previous match cycles are protected from cleanup.
- Match sequence numbers remain unchanged.
- User accounts, predictions, chat messages and innings summaries are preserved.

The retention threshold is not a strict total database size cap.

Security controls include hashed passwords, JWT authentication, role checks,
request validation, chat rate limiting, restricted CORS origins and
environment-based credentials. Database uniqueness constraints protect
delivery sequences and prediction records.

These controls do not represent a formal security audit.

## Testing

Backend tests are located in `backend/tests/` and cover cricket simulation,
predictions, fan chat, match intelligence and innings summaries.

Run tests from the backend directory with a separate test database and test
configuration, not the production database:

```powershell
python -m pytest tests -v
```

Check AI connectivity from the same directory:

```powershell
python -m app.check_ai
```

Build the frontend from `frontend/`:

```powershell
npm run build
```

### Recorded Test Results

**Local WebSocket load test**

- 50 concurrent clients connected.
- 150 deliveries received across the test.
- Average latency reported by the test script: 27.13 ms.
- Maximum latency reported by the test script: 63.06 ms.

**Production WebSocket performance**

A 50-message sample was measured before and after delivery optimizations.

Before optimization:

- Maximum measured interval: 3,340.21 ms.
- Intervals above 3 seconds: 2 out of 50 reported measurements.

After optimization:

- Maximum measured interval: 2,751.27 ms.
- Intervals above 3 seconds: 0 out of 50 reported measurements.
- Median measured interval: 2,005.16 ms.

These are message arrival intervals, not network latency measurements.
The later sample includes initial fast replay messages. The measurements
do not guarantee future delivery timing under load.

**Other development checks**

- 10 isolated data-retention and reconnect-recovery checks passed.
- Production HTTP and WebSocket connectivity passed.
- Cloudflare, Groq and OpenRouter connectivity passed on the deployed host.
- Frontend production build completed successfully.

## Deployment

### Backend: Lunafy

- Entry point: `lunafy_start.py`.
- Runtime: Python 3.11, one Uvicorn worker.
- Application port: 3000.
- Configure private backend environment variables on the host.

### Database: Supabase

- Managed PostgreSQL stores the application's persistent data.
- Configure the connection string through the backend environment.

### Frontend: Vercel

- Root directory: `frontend`.
- Framework: Vite.
- Build command: `npm run build`.
- Output directory: `dist`.
- Set `VITE_API_URL=https://krikbuzz-live.lunafy.dev`.

Include the exact production frontend origin in backend CORS configuration:

```dotenv
CORS_ORIGINS=["https://krikbuzz-live-swart-iota.vercel.app"]
```

The frontend derives the secure WebSocket URL from the backend origin.
The deployed demo depends on free hosting availability and renewal.

## Limitations and Future Improvements

- The current backend has a single simulator and an in-memory event hub.
- The local 50-client load test does not establish production capacity.
- AI features remain subject to external provider quotas and availability.
- Raw delivery history is limited by the retention policy.
- Chat, prediction and summary records can continue to grow.

For larger deployments, separate the simulator from WebSocket gateways, introduce a shared event broker such as Redis, use shared rate limiting, cache read-heavy endpoints and perform progressive load testing.

These are proposed improvements, not implemented features. Redis is not a dependency of the current project.

## Author

**Rushikesh Zanwar**

[GitHub: Rushikesh2808](https://github.com/Rushikesh2808)
