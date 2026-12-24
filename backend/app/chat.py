import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import SessionLocal, get_db
from .models import ChatMessage, Match, User
from .schemas import ChatRequest
from .security import get_current_user
from .rate_limiter import chat_limiter
from .moderation import moderate_chat
from .ai_service import AIUnavailable
from .hub import hub

router = APIRouter(prefix="/api/matches", tags=["Fan Chat"])
chat_write_lock = asyncio.Lock()

def match_exists(match_id):
    with SessionLocal() as db:
        return db.get(Match, match_id) is not None

def serialize_message(message, name):
    timestamp = message.created_at
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    return {
        "id": message.id,
        "matchId": message.match_id,
        "userId": message.user_id,
        "name": name,
        "text": message.text,
        "timestamp": timestamp.isoformat(),
        "moderatedBy": message.moderated_by
    }

def save_message(match_id, user_id, name, text, provider):
    with SessionLocal.begin() as db:
        message = ChatMessage(
            match_id=match_id,
            user_id=user_id,
            text=text,
            moderated_by=provider,
            created_at=datetime.now(timezone.utc)
        )
        db.add(message)
        db.flush()
        return serialize_message(message, name)

@router.post("/{match_id}/chat", status_code=201)
async def send_chat(
    match_id: str,
    data: ChatRequest,
    user: User = Depends(get_current_user)
):
    if not await asyncio.to_thread(match_exists, match_id):
        raise HTTPException(status_code=404, detail="Match not found")

    retry_after = chat_limiter.check(user.id)

    if retry_after:
        raise HTTPException(
            status_code=429,
            detail="Too many messages. Please wait.",
            headers={"Retry-After": str(retry_after)}
        )

    try:
        allowed, provider = await moderate_chat(data.text)
    except AIUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Chat moderation temporarily unavailable. Please retry."
        )

    if not allowed:
        raise HTTPException(
            status_code=422,
            detail="Message rejected by moderation"
        )

    async with chat_write_lock:
        message = await asyncio.to_thread(
            save_message, match_id, user.id, user.name, data.text, provider
        )

        hub.broadcast(match_id, {
            "type": "chat",
            "matchId": match_id,
            "message": message
        })

    return {"message": message}

@router.get("/{match_id}/chat")
def chat_history(
    match_id: str,
    limit: int = Query(50, ge=1, le=100),
    after: int | None = Query(None, ge=0),
    db: Session = Depends(get_db)
):
    if db.get(Match, match_id) is None:
        raise HTTPException(status_code=404, detail="Match not found")

    query = (
        select(ChatMessage, User.name)
        .join(User, ChatMessage.user_id == User.id)
        .where(ChatMessage.match_id == match_id)
    )

    if after is not None:
        query = query.where(ChatMessage.id > after).order_by(ChatMessage.id.asc())
    else:
        query = query.order_by(ChatMessage.id.desc())

    rows = db.execute(query.limit(limit)).all()
    messages = [serialize_message(message, name) for message, name in rows]

    if after is None:
        messages.reverse()

    return {"messages": messages}