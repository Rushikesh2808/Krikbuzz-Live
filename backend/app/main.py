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

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_demo_match()

    simulator_task = asyncio.create_task(simulate_forever())
    commentary_task = asyncio.create_task(commentary_worker())

    try:
        yield
    finally:
        simulator_task.cancel()
        commentary_task.cancel()

        await asyncio.gather(
            simulator_task,
            commentary_task,
            return_exceptions=True
        )

app = FastAPI(
    title="Krikbuzz Live API",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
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

@app.get("/api/health")
async def health():
    return {"status": "ok"}