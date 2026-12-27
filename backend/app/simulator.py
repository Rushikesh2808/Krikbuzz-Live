import asyncio
import logging
from sqlalchemy import select
from .database import SessionLocal
from .models import Match, Ball
from .cricket import initial_state, generate_ball
from .hub import hub
from .prediction_engine import settle_predictions, build_leaderboard, next_prediction_window
from .commentary import attach_fallback
from .summaries import create_pending_summary
from time import perf_counter
from .notifications import enqueue_wicket

logger = logging.getLogger("uvicorn.error")
match_lock = asyncio.Lock()

def ensure_demo_match():
    with SessionLocal.begin() as db:
        match = db.get(Match, "demo")
        if match is None:
            db.add(Match(
                id="demo",
                name="India vs Australia",
                seq=0,
                state=initial_state()
            ))

def persist_delivery(match_id):
    started = perf_counter()
    with SessionLocal.begin() as db:
        match = db.scalar(
            select(Match).where(Match.id == match_id).with_for_update()
        )

        if match is None:
            raise ValueError("Match not found")

        next_seq = match.seq + 1
        new_state, event = generate_ball(match.state, next_seq, match_id)

        match.seq = next_seq
        match.state = new_state

        changed = settle_predictions(db, event)

        event["predictionWindow"] = next_prediction_window(new_state, event)
        event = attach_fallback(event)

        summary = create_pending_summary(db, event)

        db.add(Ball(
            match_id=match_id,
            seq=next_seq,
            cycle=event["cycle"],
            innings=event["innings"],
            over=event["over"],
            payload=event
        ))

        if changed:
            db.flush()
            leaderboard = build_leaderboard(db, match_id)
        else:
            leaderboard = None

    elapsed = (perf_counter() - started) * 1000

    if elapsed > 1500:
        logger.warning("Slow delivery %s: %.0f ms", next_seq, elapsed)

    return event, leaderboard, summary

async def produce_ball(match_id="demo"):
    async with match_lock:
        event, leaderboard, summary = await asyncio.to_thread(persist_delivery, match_id)

        hub.broadcast(match_id, event)

        if leaderboard is not None:
            hub.broadcast(match_id, {
                "type": "leaderboard",
                "matchId": match_id,
                "leaderboard": leaderboard
            })

        if summary is not None :
            hub.broadcast(match_id, {
                "type" : "innings_summary",
                "matchId" : match_id,
                "summary" : summary
            })

        try:
            enqueue_wicket(event)
        except Exception:
            logger.warning("Wicket alert could not be queued")

        return event

async def simulate_forever():
    while True:
        started = asyncio.get_running_loop().time()
        try:
            await produce_ball("demo")
        except Exception:
            logger.exception("Ball simulation failed")
        elapsed = asyncio.get_running_loop().time() - started
        await asyncio.sleep(max(0, 2 - elapsed))