import asyncio
import logging
from pydantic import BaseModel
from sqlalchemy import select
from .database import SessionLocal
from .models import Ball, Match, InningsSummary
from .statistics import build_scorecard
from .ai_service import ai_service, AIUnavailable, AISafetyBlocked
from .hub import hub
from .config import settings

logger = logging.getLogger(__name__)

class SummaryResult(BaseModel):
    highlights: list[str]

def summary_candidates(events):
    score = events[-1]["score"]
    card = build_scorecard(events, score)
    innings = card["innings"][-1]

    team = innings["team"]
    batters = innings["batters"]
    bowlers = innings["bowlers"]

    top_runs = max(player["runs"] for player in batters)
    top_batters = ", ".join(
        player["name"] for player in batters if player["runs"] == top_runs
    )

    top_wickets = max(player["wickets"] for player in bowlers)
    top_bowlers = ", ".join(
        player["name"] for player in bowlers if player["wickets"] == top_wickets
    )

    fours = sum(player["fours"] for player in batters)
    sixes = sum(player["sixes"] for player in batters)
    extras = sum(event["extras"] for event in events)

    bowling_highlight = (
        f"{top_bowlers} led the bowling with {top_wickets} wicket(s)."
        if top_wickets else "No wickets fell during the innings."
    )

    return [
        f'{team} finished at {score["runs"]}/{score["wickets"]} after {score["overs"]} overs, with a run rate of {score["runRate"]:.2f}.',
        f"{top_batters} led the batting with {top_runs} runs.",
        bowling_highlight,
        f"{team} recorded {fours} fours and {sixes} sixes.",
        f"{extras} extras were recorded during the innings."
    ]

def validate_summary(result, candidates):
    return (
        len(result.highlights) == 3
        and len(set(result.highlights)) == 3
        and candidates[0] in result.highlights
        and all(line in candidates for line in result.highlights)
    )

def serialize_summary(summary):
    return {
        "matchId": summary.match_id,
        "cycle": summary.cycle,
        "innings": summary.innings,
        "endSeq": summary.end_seq,
        "team": summary.team,
        "highlights": summary.highlights,
        "source": summary.source,
        "pending": summary.pending
    }

def create_pending_summary(db, event):
    if not event["score"]["inningsComplete"]:
        return None

    existing = db.scalar(
        select(InningsSummary).where(
            InningsSummary.match_id == event["matchId"],
            InningsSummary.cycle == event["cycle"],
            InningsSummary.innings == event["innings"]
        )
    )

    if existing:
        return serialize_summary(existing)

    previous = db.scalars(
        select(Ball)
        .where(
            Ball.match_id == event["matchId"],
            Ball.cycle == event["cycle"],
            Ball.innings == event["innings"],
            Ball.seq < event["seq"]
        )
        .order_by(Ball.seq.asc())
    ).all()

    events = [ball.payload for ball in previous] + [event]
    candidates = summary_candidates(events)

    summary = InningsSummary(
        match_id=event["matchId"],
        cycle=event["cycle"],
        innings=event["innings"],
        end_seq=event["seq"],
        team=event["score"]["battingTeam"],
        candidates=candidates,
        highlights=candidates[:3],
        source="fallback",
        pending=True
    )

    db.add(summary)
    return serialize_summary(summary)

def get_pending_summary():
    with SessionLocal() as db:
        summary = db.scalar(
            select(InningsSummary)
            .where(InningsSummary.pending.is_(True))
            .order_by(InningsSummary.end_seq.desc())
            .limit(1)
        )

        if summary is None:
            return None

        return {
            "id": summary.id,
            "candidates": summary.candidates
        }

def save_ai_summary(summary_id, highlights, provider):
    with SessionLocal.begin() as db:
        summary = db.get(InningsSummary, summary_id)

        if summary is None or not summary.pending:
            return None

        summary.highlights = highlights
        summary.source = provider
        summary.pending = False

        return serialize_summary(summary)

async def process_summary():
    if not hub.has_viewers("demo"):
        return

    pending = await asyncio.to_thread(get_pending_summary)

    if pending is None:
        return

    candidates = pending["candidates"]

    instruction = (
        "Select the three most important cricket innings highlights. "
        "Return only three unique candidate indices. "
        "Indexes are zero-based. Always include index 0."
    )

    result, provider = await ai_service.generate_json(
        instruction,
        {"candidates": dict(enumerate(candidates))},
        SummarySelection,
        providers=("cloudflare",),
        validator=lambda result: validate_selection(result, candidates)
    )

    highlights = [candidates[index] for index in result.indices]

    summary = await asyncio.to_thread(
        save_ai_summary,
        pending["id"],
        highlights,
        provider
    )

    if summary:
        hub.broadcast(summary["matchId"], {
            "type": "innings_summary",
            "matchId": summary["matchId"],
            "summary": summary
        })

async def summary_worker():
    next_run = 0.0
    while True:
        now = asyncio.get_running_loop().time()
        if hub.has_viewers("demo") and now >= next_run:
            next_run = now + max(10, settings.ai_summary_interval_seconds)
            try:
                await process_summary()
            except (AIUnavailable, AISafetyBlocked):
                logger.warning("AI innings summary temporarily unavailable")
            except Exception:
                logger.exception("Summary worker failed")
        await asyncio.sleep(10)

def backfill_recent_summaries():
    with SessionLocal.begin() as db:
        balls = db.scalars(
            select(Ball)
            .where(Ball.match_id == "demo")
            .order_by(Ball.seq.desc())
            .limit(600)
        ).all()

        completed = [
            ball.payload for ball in balls
            if ball.payload["score"]["inningsComplete"]
        ]

        for event in completed[:4]:
            create_pending_summary(db, event)
            db.flush()

def get_summaries(match_id, cycle=None, limit=6):
    with SessionLocal() as db:
        if db.get(Match, match_id) is None:
            return None

        query = select(InningsSummary).where(
            InningsSummary.match_id == match_id
        )

        if cycle is not None:
            query = query.where(InningsSummary.cycle == cycle)

        summaries = db.scalars(
            query.order_by(InningsSummary.end_seq.desc()).limit(limit)
        ).all()

        return [serialize_summary(summary) for summary in summaries]

class SummarySelection(BaseModel):
    indices: list[int]

def validate_selection(result, candidates):
    return (
        len(result.indices) == 3
        and len(set(result.indices)) == 3
        and 0 in result.indices
        and all(0 <= index < len(candidates) for index in result.indices)
    )