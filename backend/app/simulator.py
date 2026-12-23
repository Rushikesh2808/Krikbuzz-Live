import asyncio
import logging
from sqlalchemy import select
from .database import SessionLocal
from .models import Match, Ball
from .cricket import initial_state, generate_ball
from .hub import hub

logger = logging.getLogger(__name__)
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

        db.add(Ball(
            match_id=match_id,
            seq=next_seq,
            cycle=event["cycle"],
            innings=event["innings"],
            over=event["over"],
            payload=event
        ))
    return event

async def produce_ball(match_id="demo"):
    async with match_lock:
        event = await asyncio.to_thread(persist_delivery, match_id)
        hub.broadcast(match_id, event)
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