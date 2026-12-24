import asyncio
from fastapi import APIRouter, HTTPException
from .schemas import AskRequest
from .statistics import get_match_snapshot
from .match_qa import classify_question, ground_answer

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
