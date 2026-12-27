# Krikbuzz Live

A real-time cricket match centre built with FastAPI, React, PostgreSQL and
WebSockets. Follow a continuously simulated India vs Australia T20 match,
predict upcoming overs, interact with other fans and explore match statistics
through AI-assisted features. Opt in to wicket notifications even when
the match tab is closed.

Built for the India AI Open Round 2 full-stack development assignment.

**Note:** This is a cricket simulation, not a live feed of real-world matches.

## Live Demo

- **Application:** [Krikbuzz Live](https://krikbuzz-live-swart-iota.vercel.app/)
- **Backend:** [krikbuzz-live.lunafy.dev](https://krikbuzz-live.lunafy.dev)
- **API documentation:** [Swagger UI](https://krikbuzz-live.lunafy.dev/docs)
- **API health:** [Health endpoint](https://krikbuzz-live.lunafy.dev/api/health)

## Test Logins and Evaluation

The live scoreboard, ball-by-ball commentary and
match statistics can be accessed without authentication.

### Demo Fan Account

- Email: fantest123@gmail.com
- Password: FanTest@123
- Role: Fan

The demo account can be used to test predictions,
leaderboard participation, moderated fan chat and
wicket push notifications.

Evaluators can also register a separate fan account
through the signup interface.

### Administrator Access

Administrator privileges are restricted to protected
backend operations, including manual match simulation.

The application does not include a separate admin
dashboard. Administrative credentials are intentionally
not published for security reasons.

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

### Wicket notifications (bonus feature)

- Opt-in browser push alerts for newly committed wickets.
- Sign in to enable notifications using the bell in the header; opt out at any time.
- Alerts include the batter, bowler, score and overs.
- Clicking an alert opens or focuses the match website.
- Background delivery works without an open match tab on the tested Chrome setup.

### AI features

- **Commentary:** AI selects factual commentary from allowed descriptions.
- **Ask the Match:** AI interprets questions; backend code grounds answers in
  stored match statistics.
- **Chat moderation:** local checks and AI classification filter messages
  before publication.
- **Innings highlights:** AI selects highlights from facts calculated by the
  application.

## Feature Status

**Implemented and tested**

- Live match simulation, scoreboard, current over and detailed scorecard.
- WebSocket event fan-out, ordered replay and snapshot recovery for expired
  delivery cursors.
- User registration and login, predictions, scoring and leaderboard.
- Fan chat with AI moderation, AI-assisted commentary, Ask the Match and
  innings highlights.
- Persistent PostgreSQL storage and delivery-history retention.
- Optional wicket Web Push alerts, including delivery after the match tab
  is closed on the tested browser.

**Deployed:** React frontend on Vercel, FastAPI backend on Lunafy and
PostgreSQL on Supabase.

**Not implemented:** Redis, multi-worker event distribution and large-scale
production load validation. See the recorded test results for the actual
test scope and measurements.

## Technology Stack

- **Frontend:** React, Vite, JavaScript, CSS, Lucide React.
- **Backend:** Python, FastAPI, Uvicorn, asyncio.
- **Real-time communication:** WebSockets.
- **Database:** PostgreSQL (Supabase), SQLAlchemy and Psycopg.
- **Local database option:** SQLite.
- **Authentication:** JWT and Argon2 password hashing.
- **AI:** Cloudflare Workers AI, Groq and OpenRouter; optional Gemini integration.
- **Web Push:** browser Push API, service worker, VAPID and pywebpush.
- **Testing:** pytest and a custom WebSocket load test.
- **Deployment:** Vercel (frontend), Lunafy (backend), Supabase (database).

## Architecture

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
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
    S -->|New committed wicket| N[Notification queue and worker]
    B -->|Store subscriptions| D
    N -->|Read subscriptions| D
    N -->|Web Push with VAPID| PS[Browser push service]
    PS --> SW[Browser service worker]
    SW -->|Display notification| U
```

The backend uses one Uvicorn worker. The simulator, match synchronization lock
and WebSocket event hub are process-local.

- PostgreSQL stores match state, ordered deliveries, accounts, predictions,
  approved chat messages, innings summaries and push subscriptions.
- REST endpoints provide snapshots, authentication and application actions.
- WebSockets broadcast committed deliveries and other application events.
- Background workers handle AI commentary and innings highlights separately
  from the simulator.
- A bounded, independent Web Push worker delivers wicket alerts after
  the normal commit and WebSocket broadcast.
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
│   │   ├── retention.py
│   │   └── notifications.py
│   ├── tests/
│   │   └── test_notifications.py
│   ├── generate_vapid.py
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── public/
│   │   └── push-sw.js
│   ├── src/
│   │   ├── components/
│   │   │   └── WicketAlerts.jsx
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── useAuth.js
│   │   └── useLiveMatch.js
│   ├── .env.example
│   └── package.json
├── lunafy_start.py
├── requirements.txt
├── README.md
└── ARCHITECTURE.md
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

**Optional wicket push configuration**

```dotenv
PUSH_ENABLED=false
VAPID_PUBLIC_KEY=
VAPID_PRIVATE_KEY=
VAPID_SUBJECT=
```

To enable alerts, install the backend requirements (including
`pywebpush==2.5.0`), run `python generate_vapid.py` from `backend/`, and
store the generated keys in the private backend environment. Set
`PUSH_ENABLED=true` and a valid contact URI (for example,
`mailto:your-email@example.com`) as `VAPID_SUBJECT`. Restart the backend
after changing its configuration. Keep the signing keys stable across
redeployments. Use HTTPS in production or localhost during development.

### Frontend

- `VITE_API_URL`: public backend origin.

Never place database credentials, AI API keys, JWT secrets or VAPID private
keys in frontend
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

**Wicket notifications**

- `GET /api/notifications/public-key`: retrieve the public VAPID key.
- `POST /api/notifications/subscribe`: register a browser subscription (authenticated).
- `POST /api/notifications/unsubscribe`: remove an owned subscription (authenticated).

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

## Background Wicket Alerts

The bell registers a browser service worker and a Web Push subscription
after the fan grants permission. The authenticated subscription is stored
in PostgreSQL. When a new wicket is committed and broadcast, the simulator
enqueues an alert without waiting for external push requests. A separate
worker sends the alert through the browser's push service. The service
worker displays it even when the match tab is closed.

Alerts are best-effort: no historical wicket notifications are sent during
WebSocket replay, and push-service acceptance does not guarantee display.
Delivery depends on browser and operating-system settings. This is not an
offline match viewer or a guarantee of delivery after the browser itself closes.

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

## AI Usage Log

### AI-assisted development

During development of Krikbuzz Live, ChatGPT assisted with the following:

- Breaking the assignment into milestones, planning the architecture and
  explaining implementation choices.
- Generating and revising portions of the backend and frontend code,
  including the notification integration.
- Diagnosing issues in AI provider handling, match Q&A, replay, database
  retention, UI layout and deployment.
- Drafting testing instructions, test cases and project documentation.

The developer integrated the suggested changes into the project, ran local
and production verification, reported the results and deployed the
application. Recorded test results are distinguished from proposed
improvements.

### AI usage in the running application

- **Ball-by-ball commentary:** selects a validated description from
  predefined factual options derived from a committed delivery.
- **Ask the Match:** interprets questions into supported intents; backend
  grounding code obtains the answer from stored match data.
- **Fan chat moderation:** classifies submitted messages before publication,
  in addition to local abuse checks. Unverified messages are not published.
- **Innings highlights:** selects validated highlights calculated from
  recorded innings statistics.

Cloudflare Workers AI, Groq and OpenRouter passed deployed connectivity
checks. Gemini is an optional provider that was unavailable from the
deployment region during testing. LLM calls use structured response
validation and provider failover where configured.

The simulator, scoring, database updates, replay and wicket push payloads
do not depend on an LLM. AI model availability and correctness are not
guaranteed.

## Data Retention and Security

- Delivery cleanup runs periodically in batches of up to 500.
- The default threshold is 86,400 deliveries.
- Current and previous match cycles are protected from cleanup.
- Match sequence numbers remain unchanged.
- User accounts, predictions, chat messages, innings summaries and push
  subscriptions are preserved by ball retention.

The retention threshold is not a strict total database size cap.

Security controls include hashed passwords, JWT authentication, role checks,
request validation, chat rate limiting, restricted CORS origins and
environment-based credentials. Database uniqueness constraints protect
delivery sequences and prediction records.

Push subscriptions are authenticated and ownership-checked. HTTPS endpoint
allowlisting, key validation, no outbound redirects and subscription limits
restrict misuse. Expired subscriptions are removed on HTTP 404 or 410.

These controls do not represent a formal security audit.

## Testing

Backend tests are located in `backend/tests/` and cover cricket simulation,
predictions, fan chat, match intelligence, innings summaries and notifications.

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

**Realtime fan-out and missed-ball recovery**

- Production before Web Push: two clients received five tested balls with
  maximum observed arrival skew of 539.78 ms. A 10-second disconnect was
  followed by all six missed balls in order, then continued live streaming.
- Local after Web Push: two clients received five tested balls with maximum
  observed arrival skew of 0.16 ms. All five missed balls after a 10-second
  disconnect were replayed in order, then live streaming continued.
- These are small-sample arrival-skew measurements, not an end-to-end
  latency guarantee. Production fan-out/replay has not been re-measured
  after the notification deployment.

**Wicket notification checks**

- All 52 backend tests passed, including three notification unit tests:
  endpoint allowlist, confirmed-wicket queue deduplication and disabled/full
  queue handling.
- Local manual checks passed: actual wicket notification, tab closed,
  notification click and disabling alerts.
- Production: bell, actual wicket notification and receipt with match tab
  closed were confirmed by the developer.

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
- Configure private backend environment variables on the host, including
  VAPID settings when wicket push is enabled.

### Database: Supabase

- Managed PostgreSQL stores the application's persistent data.
- Configure the connection string through the backend environment.

### Frontend: Vercel

- Root directory: `frontend`.
- Framework: Vite.
- Build command: `npm run build`.
- Output directory: `dist`.
- Set `VITE_API_URL=https://krikbuzz-live.lunafy.dev`.
- The static build includes `/push-sw.js`. No VAPID private key is needed on Vercel.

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
- Web Push supports allowlisted browser endpoints; Chrome delivery was
  manually verified. Alerts are limited to 30 subscriptions overall and
  three per user in this single-process demo. The queue is in memory and
  may drop alerts under overload or on restart.

For larger deployments, separate the simulator from WebSocket gateways,
introduce a shared event broker such as Redis, use shared rate limiting,
cache read-heavy endpoints and perform progressive load testing.

These are proposed improvements, not implemented features. Redis is not a
dependency of the current project.

See [ARCHITECTURE.md](ARCHITECTURE.md) for internal workflows, data design
and scaling trade-offs.

## Author

**Rushikesh Zanwar**

[GitHub: Rushikesh2808](https://github.com/Rushikesh2808)
