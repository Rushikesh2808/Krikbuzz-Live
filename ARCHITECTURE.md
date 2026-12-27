# Krikbuzz Live — Architecture

This document describes the implemented architecture of Krikbuzz Live, a
continuously simulated T20 cricket application. It complements the
[README](README.md) with the internal workflows, data model, reliability
mechanisms and engineering trade-offs.

The system currently runs a single FastAPI process with an in-memory
WebSocket hub. It does not use Redis, a distributed message broker or
multiple backend workers.

## 1. System Architecture

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
flowchart TD
    Fan["Fan / browser"] <-->|HTTPS and WSS| FE["React + Vite / Vercel"]
    FE <-->|REST requests| API
    FE <-->|WebSocket events| WS

    subgraph Backend["FastAPI / Lunafy — one worker"]
        API["REST routes"]
        WS["WebSocket endpoint"]
        HUB["In-memory event hub"]
        SIM["Cricket simulator"]
        AI["AI service"]
        COM["Commentary worker"]
        SUM["Innings summary worker"]
        RET["Retention worker"]
        NQ["Bounded wicket queue"]
        NW["Notification worker"]
        SIM -->|"Enqueue confirmed wicket after broadcast"| NQ
        NQ --> NW
        SIM -->|"Broadcast after commit"| HUB
        COM -->|"Commentary update"| HUB
        SUM -->|"Summary update"| HUB
        API -->|"Approved chat messages"| HUB
        HUB --> WS
        COM --> AI
        SUM --> AI
        API -->|"Moderation and Q&A"| AI
    end

    API <-->|Read and write| DB[("Supabase PostgreSQL")]
    SIM <-->|Transaction| DB
    WS -->|"Read missed deliveries"| DB
    COM <-->|Read and update| DB
    SUM <-->|Read and update| DB
    RET -->|"Prune old deliveries"| DB
    NW -->|"Load subscriptions"| DB
    NW -->|"VAPID Web Push"| PUSH["Browser push service"]
    PUSH --> SW["Browser service worker"]
    SW -->|"OS notification"| Fan
    AI <-->|HTTPS| PROVIDERS["Cloudflare / Groq / OpenRouter / optional Gemini"]
```

### Components and responsibilities

- **Frontend:** React components render match information, predictions,
  commentary, chat, the match assistant, highlights and the notification bell. The browser uses
  REST to retrieve snapshots and issue user actions, and WebSockets for
  server-pushed events.
- **REST API:** FastAPI routers handle HTTP requests, input validation,
  authentication, predictions, chat, match intelligence and push subscriptions.
- **Simulator:** Generates cricket deliveries independently of whether
  anyone is viewing the match.
- **Event hub:** Maintains process-local subscriber queues and distributes
  events to connected WebSocket clients.
- **Database:** Stores durable match state, ordered deliveries and user data.
- **AI service:** Routes structured requests to configured model providers.
- **Background workers:** Generate deliveries, enrich commentary and
  highlights, clean up retained delivery history and send wicket alerts.

The backend owns all database and AI provider credentials and VAPID private
key material. The frontend needs the public API origin and fetches the
public VAPID key when enabling notifications.

## 2. Backend Lifecycle and Concurrency

The FastAPI lifespan in `backend/app/main.py` initializes the database tables,
ensures that the demo match exists and backfills recent completed innings
summaries. It then starts the following asynchronous workers:

- `simulate_forever()`: generate and persist the next delivery.
- `commentary_worker()`: process pending commentary in batches.
- `summary_worker()`: enrich pending innings summaries.
- Retention worker: periodically remove eligible historical deliveries.
- `notification_worker()`: process queued wicket alerts independently.

On application shutdown, background tasks are cancelled and awaited.

The SQLAlchemy database layer is synchronous. The asynchronous simulator,
WebSocket replay and AI processing paths use `asyncio.to_thread()` for
blocking database operations. AI provider requests use HTTPX's asynchronous
client. Web Push uses blocking HTTP calls in worker threads and does not
hold a database transaction during notification delivery.

The simulator and the prediction submission path coordinate using an
`asyncio.Lock` named `match_lock`. PostgreSQL row locking additionally
serializes modifications to the match row. These mechanisms serve different
purposes: the asyncio lock coordinates coroutines within the running
process, while the database lock protects the transaction against concurrent
database writers.

The deployment runs one Uvicorn worker because the local lock,
simulator lifecycle and event hub are not shared across processes.

## 3. Cricket Simulation and Persistence

Relevant files:

- `backend/app/cricket.py`
- `backend/app/simulator.py`
- `backend/app/prediction_engine.py`
- `backend/app/commentary.py`
- `backend/app/summaries.py`
- `backend/app/notifications.py`

### Cricket state

The demonstration uses the match ID `demo` and a simulated India vs Australia
T20 match. The state includes the active cycle and innings, runs, wickets,
legal balls, striker, non-striker, target and completion flags.

The generator selects a delivery outcome and applies the cricket rules
implemented by the simulator:

- Legal balls advance the over; wides and no-balls add extras without
  advancing the legal-ball count.
- A wicket outcome on a free hit is suppressed by the simulation.
- Batters rotate according to odd runs and completed overs.
- An innings ends after 120 legal balls, 10 wickets or a successful chase.
- The next delivery after a completed innings or match initializes the
  next innings or match cycle.

The match cycle changes between completed matches; the global delivery
sequence continues increasing. This distinguishes repeated demo matches
without resetting the replay cursor.

### Delivery transaction

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
sequenceDiagram
    participant S as Simulator
    participant DB as PostgreSQL
    participant H as Event hub
    participant C as WebSocket clients
    participant Q as Wicket queue

    S->>S: Acquire match_lock
    S->>DB: Begin transaction and lock match row
    DB-->>S: Current state and sequence
    S->>S: Generate delivery and next sequence
    S->>DB: Update match state and sequence
    S->>DB: Settle eligible predictions
    S->>S: Attach factual commentary
    S->>DB: Insert delivery and pending summary if needed
    S->>DB: Commit transaction
    DB-->>S: Commit successful
    S->>H: Broadcast ball and related updates
    H->>C: Enqueue events for streaming
    opt Committed wicket and push configured
        S->>Q: Non-blocking enqueue
    end
    S->>S: Release match_lock
```

`persist_delivery()` reads the match using a locking query, computes the
next event, updates the state and stores the associated records in a
SQLAlchemy transaction.

The important ordering is **commit before broadcast**. A successful
persistence call returns to the asynchronous producer before it publishes
the live ball event. A database failure rolls back the transaction rather
than intentionally publishing an uncommitted score.

AI network calls are not part of this transaction. The simulator attaches
factual commentary immediately and later AI enrichment occurs independently.
The wicket notification hook runs after the successful persistence call and
existing broadcasts. It enqueues only; neither subscription lookups nor
push-provider network calls run in the delivery transaction.

The simulation targets one delivery approximately every two seconds.
Its loop subtracts elapsed generation time from the sleep interval.
Database delays can exceed this target, so it is not a strict real-time
deadline.

## 4. Database Design

Relevant files: `backend/app/models.py`, `backend/app/database.py` and
`backend/app/notifications.py` (the push subscription model).

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
erDiagram
    MATCHES ||--o{ BALLS : contains
    MATCHES ||--o{ PREDICTIONS : receives
    USERS ||--o{ PREDICTIONS : submits
    MATCHES ||--o{ CHAT_MESSAGES : contains
    USERS ||--o{ CHAT_MESSAGES : sends
    MATCHES ||--o{ INNINGS_SUMMARIES : records
    USERS ||--o{ PUSH_SUBSCRIPTIONS : registers
```

### Persistent entities

- **users:** user ID, name, unique email, password hash, role and creation time.
- **matches:** match identifier, name, latest sequence and JSON state.
- **balls:** match ID, sequence, cycle, innings, over, JSON event payload and
  optional saved commentary.
- **predictions:** user and match IDs, cycle, innings, over, predicted range,
  result status, points and actual runs.
- **chat_messages:** match and user IDs, approved message text, moderation
  source and creation timestamp.
- **innings_summaries:** match ID, cycle, innings, ending sequence, team,
  candidate highlights, selected highlights, source and pending flag.
- **push_subscriptions:** SHA-256 hash of endpoint as primary key, user ID,
  endpoint, browser P-256 public key (`p256dh`) and authentication secret
  (`auth`). The model is registered before table creation at startup.

### Consistency constraints and indexes

- A unique match-and-sequence constraint prevents duplicate delivery
  records for the same match.
- A unique user, match, cycle, innings and over constraint prevents
  duplicate predictions for the same prediction window.
- A unique match, cycle and innings constraint prevents duplicate
  innings summaries.
- Foreign keys associate deliveries, predictions, chat and summaries with
  matches, and predictions, chat and push subscriptions with users.
- The push subscription primary key prevents duplicate endpoint records;
  an index supports lookups by user ID.
- Check constraints restrict user roles and prediction ranges.
- Composite ball indexes on match/cycle/sequence and
  match/cycle/innings/over support snapshot and settlement queries.
- A composite prediction settlement index supports pending prediction queries.

The JSON event payload preserves the delivery outcome and its score view.
This supports replay and calculation of scorecards without asking an AI
model to generate numerical results.

### Database connection management

Production uses PostgreSQL through Psycopg and SQLAlchemy. Local
development also supports SQLite.

The PostgreSQL engine is configured with:

- Pool size: 3.
- Maximum overflow: 2.
- Pool checkout timeout: 15 seconds.
- Connection recycle interval: 300 seconds.
- Connection pre-ping enabled.
- Connection timeout: 10 seconds.
- PostgreSQL row-lock timeout: 5 seconds.
- Idle-in-transaction session timeout: 30 seconds.

These settings help bound certain connection and locking problems. They
were introduced after a database transaction remained idle while blocking
further updates. Context-managed sessions and transactions close or roll
back when their scopes finish.

## 5. WebSocket Delivery and Reconnection

Relevant files:

- `backend/app/hub.py`
- `backend/app/websocket.py`
- `frontend/src/useLiveMatch.js`
- `frontend/src/api.js`

### Initial connection

The frontend first obtains the match state using `GET /api/matches`. It then
opens:

```text
/ws?matchId=demo&since=<last-processed-sequence>
```

The server uses the shared match lock to coordinate reading the latest
replay boundary and registering a subscriber. It replays retained
deliveries up to the captured high-water mark, then consumes newly queued
events.

Capturing the boundary while coordinating subscription with the local
producer prevents a delivery from being missed between the historical
replay and live subscription in the normal single-process workflow.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
sequenceDiagram
    participant F as Frontend
    participant W as WebSocket endpoint
    participant D as PostgreSQL
    participant H as Event hub

    F->>W: Connect with since=N
    W->>D: Read retained bounds and high-water mark H
    W->>H: Register subscriber under match_lock
    W->>D: Fetch N+1 through H in batches
    D-->>W: Retained deliveries in sequence order
    W-->>F: Replay missed deliveries
    H-->>W: Newly queued events
    W-->>F: Continue live streaming
```

### Event types

The WebSocket stream carries:

- `ball`: delivery and latest score state.
- `commentary`: AI enrichment of an existing delivery.
- `leaderboard`: updated rankings after prediction settlement.
- `chat`: an approved and stored fan message.
- `innings_summary`: an innings highlight record or its update.

Only ball events advance the delivery cursor. Commentary enrichment
updates the existing sequence instead of creating a new ball.

### Recovery and resource management

The frontend maintains its last processed delivery sequence, reconnects
with increasing retry delays and ignores already processed balls.
Sequence gaps trigger recovery rather than silently skipping deliveries.

- Retained missed deliveries are fetched in ascending sequence order,
  using batches of up to 500.
- Each subscriber has a bounded queue; overflow causes disconnection and
  reconnection rather than indefinite queue growth.
- Send operations have a timeout.
- An expired replay cursor triggers snapshot recovery using WebSocket
  close code 1008. A future or invalid cursor is also rejected.
- The frontend resets its cursor for snapshot recovery, obtains current
  match state again and reconnects.

Chat history, rankings and summaries are refreshed separately through REST
on reconnection. PostgreSQL replay and frontend de-duplication support
recovery of retained deliveries, not universal exactly-once delivery for
all event types. Wicket Web Push is separate from this stream: replay
never enqueues historical alerts.

## 6. Frontend State and Scorecards

`App.jsx` manages the active application page. The UI components display
the live dashboard, scorecard, predictions, fan chat, Ask the Match and
innings highlights. The header also exposes an opt-in notification bell
through `WicketAlerts.jsx`.

`useLiveMatch.js` handles initial data retrieval, WebSocket messages,
reconnection and periodic scorecard refreshes. Delivery merges are keyed by
sequence, chat messages by ID and innings summaries by cycle and innings.

Completed commentary or summary data is preserved when a stale response
arrives with pending information. The frontend keeps bounded recent
collections of ball, chat and summary records instead of retaining the
entire simulation history in browser memory.

The match score is updated by incoming ball events. The detailed
scorecard uses snapshots retrieved through REST; it is refreshed more
frequently while the scorecard page is active.

On the backend, `statistics.py` calculates batting and bowling aggregates
from recorded events. A match snapshot captures a sequence and its
current cycle, then obtains deliveries only up to that sequence, limiting
the effect of new deliveries arriving during retrieval.

## 7. Prediction Lifecycle

Relevant files: `predictions.py` and `prediction_engine.py`.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
flowchart TD
    A["Fan selects the upcoming over range"] --> B["Authenticate and validate prediction"]
    B --> C["Lock match and read current window"]
    C --> D{"Window valid and no existing prediction?"}
    D -->|No| E["Reject request"]
    D -->|Yes| F["Store pending prediction"]
    F --> G["Over completes or innings ends"]
    G --> H["Calculate actual runs from deliveries"]
    H --> I["Exact: 10 / adjacent: 3 / other: 0"]
    I --> J["Persist result and update leaderboard"]
    G --> K["Void predictions for unplayed overs"]
```

The user chooses one of three run ranges: `0-5`, `6-10` or `11+`.
Submission validates the cycle, innings and over against the prediction
window to prevent late or duplicate predictions.

At the end of an over or innings, actual runs are calculated from stored
deliveries including extras and the current delivery. Exact and adjacent
matches receive points; an incorrect non-adjacent range receives zero.
Predictions for later, unplayed overs in a completed innings are voided.

The settlement and match update participate in the delivery transaction.
When predictions change, the leaderboard can be recalculated and
broadcast after commit.

The optimized settlement path checks for relevant pending predictions
before doing unnecessary delivery aggregation. The leaderboard uses scored
predictions and orders users by points, correct predictions and user ID.

## 8. AI Architecture and Factual Grounding

Relevant files:

- `ai_service.py`
- `commentary.py`
- `match_qa.py`
- `intelligence.py`
- `moderation.py`
- `summaries.py`

The system uses AI for interpretation, classification and selection.
The simulation and stored events remain the source of cricket statistics.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
flowchart TD
    T["Feature-specific request"] --> A["AI service: prompt and schema"]
    A --> B["Select configured available provider"]
    B --> C["Request structured JSON"]
    C --> D{"Schema and feature validation"}
    D -->|Valid| E["Return validated result"]
    D -->|Invalid or provider error| F["Try another eligible provider"]
    F --> B
    F -->|"None available"| G["Feature-specific fallback or error"]
```

### Ball-by-ball commentary

1. A simulator delivery receives immediate factual commentary.
2. The independent commentary worker fetches pending deliveries in batches.
3. Backend code builds factual descriptions from each ball's recorded
   batter, bowler, outcome and score.
4. The model chooses an allowed description for each supplied sequence.
5. Validation checks the sequence coverage, absence of duplicate entries
   and membership of each returned line in its allowed descriptions.
6. Valid results are stored and commentary-only updates are broadcast.

AI commentary does not create a second delivery or modify the score.

### Ask the Match

The request handler retrieves a scorecard and delivery snapshot. AI
interprets the user's natural-language question into a supported intent.
Backend grounding code uses the recorded match data to calculate or
retrieve an answer. The response describes the snapshot using a cycle
and sequence marker.

This prevents the language model from being the authority for score
numbers, but incorrect intent classification is still possible.
Unsupported or ambiguous requests can return a limitation.

### Fan chat moderation

- The application requires an authenticated user for message submission.
- A per-user rate limiter restricts repeated requests.
- Local abuse patterns are checked; eligible content is sent for AI
  classification as untrusted chat text.
- The moderation response is schema-validated.
- Rejected messages are not stored or broadcast.
- If providers cannot verify a message, the endpoint fails closed rather
  than publishing unmoderated content.

The saved message records the moderation source. Moderation accuracy
depends on the configured rules and models.

### Innings highlights

On innings completion, backend statistics produce a list of factual
highlight candidates. The pending summary is stored with initial
fallback highlights.

The summary worker asks AI to select three distinct candidate indices,
including the required score highlight. The validator rejects selections
that are duplicated or outside the candidate list. A valid selection
updates the stored record and produces an innings-summary event.

### Provider handling

The shared AI service supports Cloudflare Workers AI, Groq, OpenRouter and
optional Gemini. Feature-specific provider orders allow a failed or
unavailable provider to be skipped or replaced by another eligible option.
Requests use timeouts and bounded concurrency. Rate-limit responses
trigger provider cooldowns, and structured-response validation prevents
invalid output from being applied.

Gemini returned a location restriction from the deployed environment
during connectivity testing. Cloudflare, Groq and OpenRouter passed
their connectivity checks on that host.

Factual fallbacks keep the simulator independent of external AI
availability. The fallback for moderation is deliberately different:
unverified messages are not published.

## 9. Authentication and Security Boundaries

Relevant files: `auth.py`, `security.py`, `schemas.py`, `rate_limiter.py`.

- Registration creates fan accounts and passwords are stored as Argon2
  hashes.
- Login produces a JWT bearer token; protected actions require a valid
  token.
- Role checks distinguish fan actions from administrator actions.
- Pydantic models validate API inputs and AI responses.
- CORS configuration permits explicitly configured frontend origins.
  CORS is a browser access policy, not a replacement for authentication.
- AI credentials, database credentials, JWT secrets and VAPID private keys remain backend
  configuration and must not be included in tracked files or Vite
  environment variables.
- HTTP and WebSocket access use HTTPS/WSS in the public deployment.

Live scores and match information are public by design. These mechanisms
are implemented application controls, not a claim of a completed security
audit.

## 10. Delivery History Retention

Relevant file: `backend/app/retention.py`.

Continuous ball generation would otherwise cause the raw events table to
grow without a defined retention policy.

The current cleanup worker uses three default settings:

- `BALL_RETENTION_LIMIT=86400` deliveries.
- `RETENTION_INTERVAL_SECONDS=300` seconds.
- `RETENTION_BATCH_SIZE=500` deliveries per cleanup batch.

For the demo match, it calculates the cutoff from the latest sequence and
selects eligible old deliveries for deletion in bounded batches. The
current and previous match cycles are excluded from deletion so that
recent match data is protected.

Cleanup preserves the match's sequence and other application records:
users, predictions, chat messages, innings summaries and push subscriptions.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
flowchart TD
    A["Retention worker"] --> B["Read latest match sequence and cycle"]
    B --> C["Calculate sequence cutoff"]
    C --> D["Select eligible older deliveries"]
    D --> E["Exclude current and previous cycles"]
    E --> F["Delete at most 500 records"]
    G["Reconnect with an expired cursor"] --> H["Reject unavailable replay"]
    H --> I["Frontend fetches a fresh snapshot"]
    I --> J["Reconnect at current sequence"]
```

At a two-second delivery cadence the default sequence threshold corresponds
to approximately 48 hours. Protected cycles, finite batch size and cleanup
scheduling mean that this is a threshold, not an exact time limit or a
strict row cap. Other tables can continue growing. PostgreSQL storage
allocation may also remain larger than the active row data after deletion.

## 11. Wicket Web Push Notifications

Relevant files:

- `backend/app/notifications.py`
- `backend/app/simulator.py`
- `backend/app/main.py`
- `backend/generate_vapid.py`
- `frontend/src/components/WicketAlerts.jsx`
- `frontend/public/push-sw.js`

The bonus feature delivers native browser notifications for newly
committed demo wickets. It does not depend on an open WebSocket
connection, a running match tab or an AI-generated notification.

### Subscription and delivery workflow

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
sequenceDiagram
    actor F as Fan
    participant UI as React frontend
    participant API as FastAPI
    participant DB as PostgreSQL
    participant SIM as Simulator
    participant W as Notification worker
    participant P as Browser push service
    participant SW as Service worker

    F->>UI: Sign in and enable bell
    UI->>F: Request notification permission
    UI->>API: GET public VAPID key
    UI->>SW: Register push-only worker
    UI->>P: Create browser push subscription
    P-->>UI: Endpoint and subscription keys
    UI->>API: POST authenticated subscription
    API->>DB: Validate and store subscription
    Note over SIM,DB: Wicket transaction committed
    SIM->>SIM: Broadcast existing live events
    SIM->>W: Enqueue confirmed wicket
    W->>DB: Read subscriptions and close session
    W->>P: Encrypted, VAPID-authenticated Web Push
    P-->>SW: Push event, even if match tab is closed
    SW-->>F: Display wicket notification
    F->>SW: Click notification
    SW->>UI: Focus or open match website
```

1. The bell checks browser capabilities and requests permission only on
   user action. Enabling requires authentication.
2. The client registers the same-origin `push-sw.js` service worker and
   subscribes using the backend's public VAPID key.
3. The backend validates the HTTPS endpoint and cryptographic keys, then
   persists the subscription for the authenticated user.
4. After the existing delivery commit and broadcasts, the simulator
   enqueues the wicket using its unique delivery sequence. The message
   body is constructed from factual committed event data.
5. A separate worker loads stored subscriptions and sends encrypted
   Web Push requests, using VAPID authentication.
6. The browser push service can wake the service worker without an open
   match tab. The worker displays a native notification and opens or
   focuses the website when clicked.

The service worker handles push and notification-click events only. It
does not cache the application, intercept API requests or receive the JWT.

### Bounded work, privacy and failure handling

- Enqueueing is non-blocking, with a 16-job in-memory queue. Only new
  wickets for `demo` are queued; the last queued sequence suppresses repeats.
- The worker processes sends in groups of up to three concurrent threads,
  with a 4-second request timeout and 60-second push TTL. Jobs older than
  45 seconds are skipped before processing or sending another batch.
- Full queues, expired jobs and provider failures do not stop the simulator.
  Push jobs are not durable or retried; alerts are best-effort.
- Subscription registration requires a valid JWT, endpoint and key
  validation. Only allowlisted HTTPS endpoint paths for Chrome/FCM and
  Firefox/Mozilla are accepted, and outbound redirects are blocked.
- The current single-process implementation permits up to 30 subscriptions
  overall and three per user. Subscription ownership prevents another
  account from replacing or removing the same endpoint.
- Opting out unsubscribes locally and attempts to remove the owned
  backend record. Provider HTTP 404/410 responses remove expired records.
- Only the public VAPID key is returned by the public-key endpoint.
  The VAPID private key remains backend-only; endpoints and subscription
  secrets are not exposed in logs.

Configuration uses `PUSH_ENABLED`, `VAPID_PUBLIC_KEY`,
`VAPID_PRIVATE_KEY` and `VAPID_SUBJECT`. Keys must remain stable across
restarts to avoid invalidating subscriptions. Disable the feature with
`PUSH_ENABLED=false` and restart the backend. The backend uses
`pywebpush==2.5.0`; no new application hosting service is required.

A successful push-provider HTTP response means acceptance, not confirmed
notification display. Delivery depends on the browser, OS, permissions
and external push service. Chrome delivery with the tab closed was
verified; complete browser shutdown and all browsers are not guaranteed.

## 12. Deployment and Operational Verification

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": false, "background": "#FFFFFF", "primaryColor": "#F0F6FF", "primaryTextColor": "#172B4D", "primaryBorderColor": "#6685B0", "secondaryColor": "#F4F8FC", "tertiaryColor": "#FFFFFF", "lineColor": "#465B75", "textColor": "#172B4D", "mainBkg": "#F0F6FF", "clusterBkg": "#F8FAFC", "clusterBorder": "#A4B8CF", "edgeLabelBackground": "#FFFFFF", "actorBkg": "#F0F6FF", "actorBorder": "#6685B0", "actorTextColor": "#172B4D", "signalColor": "#465B75", "signalTextColor": "#172B4D", "labelBoxBkgColor": "#FFFFFF", "labelTextColor": "#172B4D"}, "themeCSS": "background-color: #FFFFFF !important;"}}%%
flowchart TB
    G["GitHub repository"] --> V["Vercel / frontend build"]
    G --> L["Lunafy / FastAPI service"]
    U["Browser"] <-->|HTTPS| V
    U <-->|HTTPS and WSS| L
    L <-->|PostgreSQL connection| S[("Supabase")]
    L <-->|HTTPS| A["Configured AI providers"]
    L -->|"Web Push"| P["Browser push service"]
    P --> SW["Service worker on Vercel origin"]
    SW -->|"Wicket notification"| U
```

- Frontend: [Public Vercel deployment](https://krikbuzz-live-swart-iota.vercel.app/).
- Backend: [Lunafy API](https://krikbuzz-live.lunafy.dev).
- Database: Supabase PostgreSQL.
- Backend entry point: `lunafy_start.py`, one worker, port 3000.
- Frontend build uses `VITE_API_URL` to target the backend.
- Backend CORS settings allow the public frontend origin.
- Vercel serves the push service worker at `/push-sw.js`; the Lunafy
  environment contains the private VAPID configuration.
- The production simulator runs on the hosted backend, not the user's
  computer or a browser timer.

### Recorded verification

The development tests reported the following results:

- Local WebSocket load test: 50 connected clients, 150 received deliveries,
  27.13 ms average and 63.06 ms maximum latency as reported by the test script.
- Production WebSocket checks: before optimization, 2 of 50 reported
  measurements exceeded three seconds. After optimization, none of
  50 reported measurements exceeded three seconds; maximum recorded
  interval was 2,751.27 ms.
- Ten isolated retention and replay boundary tests passed, including
  preservation of current and previous cycles and expired cursor handling.
- Backend health, deployed WebSocket connectivity and frontend production
  build were verified during deployment.
- Before the Web Push deployment, a two-client production fan-out test of
  five balls measured maximum arrival skew of 539.78 ms. All six missed
  balls after a 10-second disconnect were replayed in order, followed by
  continued live streaming.
- After the notification changes, the local two-client regression test of
  five balls measured maximum arrival skew of 0.16 ms; all five missed
  balls after a 10-second disconnect were replayed in order, then live
  streaming continued. The production fan-out/replay test has not been
  repeated after Web Push deployment.
- The full local backend suite passed all 52 tests, including three new
  notification tests (endpoint allowlist, confirmed-wicket queue
  deduplication and disabled/full queue behavior).
- Local manual tests confirmed wicket display, closed-tab delivery, click
  behavior and disabling alerts. The deployed bell and actual production
  wicket alert with the match tab closed were confirmed by the developer.

The production interval measurements include initial replay effects and
are not isolated network latency measurements. The local load test is
not evidence of a 100,000-client production capacity.

## 13. Engineering Decisions and Current Limits

### Why PostgreSQL?

The application needs persistent data, unique delivery and prediction
constraints, and transaction semantics. PostgreSQL supplies these
properties; SQLite is useful for local development and isolated testing.

### Why use WebSockets alongside REST?

A live score changes frequently and needs server-initiated delivery.
WebSockets push these changes without repeated score polling. REST
provides snapshots, history and request-response operations.

### Why keep AI asynchronous and constrained?

Provider latency, quota failures and incorrect outputs must not stall
ball generation or become the source of cricket facts. Asynchronous
workers, schema validation and deterministic data grounding keep the
core application behavior separate from AI calls.

### Why separate Web Push from WebSocket fan-out?

A WebSocket is for connected fans; Web Push reaches subscribed browsers
without an open match tab. Keeping the notification path after commit
and broadcast prevents external push-service latency from becoming a
dependency of the delivery transaction. The queue and worker are bounded
and best-effort, not a durable notification system.

### Why run one backend worker?

The in-memory event hub and asyncio lock are local to a process.
Starting additional workers without redesigning the producer and
event distribution could start duplicate simulators and split fan
subscriptions. A single worker avoids that configuration problem in
the current deployment.

### What would break first at 100,000 fans?

The likely initial bottleneck is one process maintaining many concurrent
WebSockets and broadcasting events to its subscriber queues over a limited
network and memory allocation. Database connections, CPU, external provider
quotas and per-client refresh requests also constrain capacity.

A future multi-process architecture would require a coordinated
authoritative simulator, a shared event broker (for example Redis),
independently scalable WebSocket gateways, shared rate limiting and
measured capacity testing.

These are future design directions only. The current project does not
implement Redis, distributed gateways or distributed locking, and has not
been tested with 100,000 simultaneous clients.

The deployed application remains a working demonstration with a
single-process backend, persistent PostgreSQL state, replayable retained
deliveries, independently processed AI features and opt-in wicket alerts.
