import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .auth import router as auth_router
from .matches import router as matches_router
from .database import Base, engine
from .simulator import ensure_demo_match, simulate_forever
from .websocket import router as websocket_router
from .predictions import router as predictions_router
from .chat import router as chat_router
from .intelligence import router as intelligence_router
from .commentary import commentary_worker
from .summaries import summary_worker, backfill_recent_summaries
from .config import settings
from .retention import retention_worker
from .notifications import router as notifications_router, notification_worker

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_demo_match()
    backfill_recent_summaries()

    simulator_task = asyncio.create_task(simulate_forever())
    commentary_task = asyncio.create_task(commentary_worker())
    summary_task = asyncio.create_task(summary_worker())
    retention_task = asyncio.create_task(retention_worker())
    notification_task = asyncio.create_task(notification_worker())

    try:
        yield
    finally:
        simulator_task.cancel()
        commentary_task.cancel()
        summary_task.cancel()
        retention_task.cancel()
        notification_task.cancel()

        await asyncio.gather(
            simulator_task,
            commentary_task,
            summary_task,
            retention_task,
            notification_task,
            return_exceptions=True
        )

app = FastAPI(
    title="Krikbuzz Live API",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(websocket_router)
app.include_router(auth_router)
app.include_router(matches_router)
app.include_router(predictions_router)
app.include_router(chat_router)
app.include_router(intelligence_router)
app.include_router(notifications_router)

@app.get("/api/health")
async def health():
    return {"status": "ok"}