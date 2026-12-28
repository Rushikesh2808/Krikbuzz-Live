import asyncio
import logging
from pydantic import BaseModel
from sqlalchemy import select
from .database import SessionLocal
from .models import Ball
from .ai_service import ai_service, AIUnavailable, AISafetyBlocked
from .hub import hub
from .config import settings

logger = logging.getLogger(__name__)

class CommentaryItem(BaseModel):
    seq: int
    line: str

class CommentaryBatch(BaseModel):
    items: list[CommentaryItem]

def commentary_options(event):
    batter = event["batter"]
    bowler = event["bowler"]
    outcome = event["outcome"]
    score = event["score"]
    total = f'{score["runs"]}/{score["wickets"]}'
    team = score["battingTeam"]

    if outcome == "W":
        lines = [
            f"Wicket! {bowler} dismisses {batter}.",
            f"{batter} departs as {bowler} takes a wicket."
        ]
    elif outcome == "WD":
        lines = [
            f"Wide from {bowler}; one extra run.",
            f"An extra run for {team} from a wide delivery."
        ]
    elif outcome == "NB":
        lines = [
            f"No ball from {bowler}. A free hit follows.",
            f"{team} receives an extra run from a no ball."
        ]
    elif outcome == "4":
        lines = [
            f"Four runs! {batter} finds a boundary.",
            f"{batter} adds four runs against {bowler}."
        ]
    elif outcome == "6":
        lines = [
            f"Six! {batter} adds six runs.",
            f"{batter} scores a maximum off {bowler}."
        ]
    elif outcome == "0":
        lines = [
            f"Dot ball from {bowler} to {batter}.",
            f"No run from {batter} on this delivery."
        ]
    else:
        runs = event["runs"]
        lines = [
            f"{batter} scores {runs} run(s).",
            f"{runs} run(s) added by {batter} against {bowler}."
        ]

    return lines + [f"{lines[0]} {team} moves to {total}."]

def attach_fallback(event):
    return {
        **event,
        "commentary": commentary_options(event)[0],
        "commentarySource": "fallback",
        "commentaryPending": True
    }

def ball_to_event(ball):
    event = dict(ball.payload)

    if ball.commentary:
        event["commentary"] = ball.commentary
        return event

    return attach_fallback(event)

def validate_commentaries(result, events):
    expected = {event["seq"]: commentary_options(event) for event in events}
    if len(result.items) != len(expected):
        return False

    seen = set()

    for item in result.items:
        if item.seq not in expected or item.seq in seen:
            return False
        if item.line not in expected[item.seq]:
            return False
        seen.add(item.seq)

    return True

def pending_balls(limit=8):
    with SessionLocal() as db:
        balls = db.scalars(
            select(Ball)
            .where(Ball.match_id == "demo", Ball.commentary.is_(None))
            .order_by(Ball.seq.desc())
            .limit(limit)
        ).all()

        return [dict(ball.payload) for ball in reversed(balls)]

def save_commentaries(items, provider):
    updates = []

    if not items:
        return updates

    sequences = [item.seq for item in items]

    with SessionLocal.begin() as db:
        balls = db.scalars(
            select(Ball).where(
                Ball.match_id == "demo",
                Ball.seq.in_(sequences),
                Ball.commentary.is_(None)
            )
        ).all()

        balls_by_seq = {ball.seq: ball for ball in balls}

        for item in items:
            ball = balls_by_seq.get(item.seq)

            if ball is None or ball.commentary is not None:
                continue

            ball.commentary = item.line
            ball.payload = {
                **ball.payload,
                "commentary": item.line,
                "commentarySource": provider,
                "commentaryPending": False
            }

            updates.append({
                "type": "commentary",
                "matchId": "demo",
                "seq": item.seq,
                "commentary": item.line,
                "commentarySource": provider,
                "commentaryPending": False
            })

    return updates

async def process_commentary_batch():
    if not hub.has_viewers("demo"):
        return

    events = await asyncio.to_thread(pending_balls)

    if not events:
        return

    payload = {
        "balls": [
            {
                "seq": event["seq"],
                "batter": event["batter"],
                "bowler": event["bowler"],
                "outcome": event["outcome"],
                "score": event["score"],
                "allowedLines": commentary_options(event)
            }
            for event in events
        ]
    }

    instruction = (
        "You are a cricket commentator. "
        "For every supplied ball select exactly one line from its allowedLines. "
        "Use the corresponding sequence number. "
        "Choose varied and appropriate descriptions. "
        "Do not modify or invent any facts."
    )

    result, provider = await ai_service.generate_json(
        instruction,
        payload,
        CommentaryBatch,
        providers=("cloudflare",),
        validator=lambda result: validate_commentaries(result, events)
    )

    updates = await asyncio.to_thread(
        save_commentaries, result.items, provider
    )

    for update in updates:
        hub.broadcast("demo", update)

async def commentary_worker():
    next_run = 0.0
    while True:
        now = asyncio.get_running_loop().time()
        if hub.has_viewers("demo") and now >= next_run:
            next_run = now + max(5, settings.ai_commentary_interval_seconds)
            try:
                await process_commentary_batch()
            except (AIUnavailable, AISafetyBlocked):
                logger.warning("AI commentary temporarily unavailable")
            except Exception:
                logger.exception("Commentary worker failed")
        await asyncio.sleep(5)
