import asyncio
from fastapi import APIRouter, HTTPException
from .schemas import AskRequest
from .statistics import get_match_snapshot
from .match_qa import classify_question, ground_answer
from fastapi import Query
from .summaries import get_summaries

router = APIRouter(prefix="/api/matches", tags=["Match Intelligence"])

@router.get("/{match_id}/scorecard")
def scorecard(match_id: str):
    snapshot = get_match_snapshot(match_id)

    if snapshot is None:
        raise HTTPException(status_code=404, detail="Match not found")

    card, _ = snapshot
    return card

@router.post("/{match_id}/ask")
async def ask_match(match_id: str, data: AskRequest):
    snapshot = await asyncio.to_thread(get_match_snapshot, match_id)

    if snapshot is None:
        raise HTTPException(status_code=404, detail="Match not found")

    card, events = snapshot

    intent, provider = await classify_question(data.question, card)

    answer = ground_answer(intent, card, events)

    return {
        "answer": answer,
        "source": "stored_match_data",
        "provider": provider,
        "asOfSeq": card["seq"],
        "cycle": card["cycle"]
    }

@router.get("/{match_id}/summaries")
def innings_summaries(
    match_id: str,
    cycle: int | None = Query(None, ge=1),
    limit: int = Query(6, ge=1, le=20)
):
    summaries = get_summaries(match_id, cycle, limit)

    if summaries is None:
        raise HTTPException(status_code=404, detail="Match not found")

    return {"summaries": summaries}

