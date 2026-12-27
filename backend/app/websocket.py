import asyncio
from contextlib import suppress
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select, func
from .database import SessionLocal
from .models import Match, Ball
from .hub import hub
from .simulator import match_lock
from .commentary import ball_to_event

router = APIRouter()

def get_replay_bounds(match_id):
    with SessionLocal() as db:
        earliest_seq = (
            select(func.min(Ball.seq))
            .where(Ball.match_id == match_id)
            .scalar_subquery()
        )

        return db.execute(
            select(Match.seq, earliest_seq)
            .where(Match.id == match_id)
        ).one_or_none()

def get_replay_batch(match_id, since, highwater):
    with SessionLocal() as db:
        balls = db.scalars(
            select(Ball)
            .where(
                Ball.match_id == match_id,
                Ball.seq > since,
                Ball.seq <= highwater
            )
            .order_by(Ball.seq.asc())
            .limit(500)
        ).all()
        return [ball_to_event(ball) for ball in balls]

async def send_event(websocket, event):
    await asyncio.wait_for(websocket.send_json(event), timeout=5)

async def stream_events(websocket, match_id, since, highwater, subscriber):
    cursor = since

    while cursor < highwater:
        if subscriber.overflow:
            await websocket.close(code=1013)
            return
        balls = await asyncio.to_thread(
            get_replay_batch, match_id, cursor, highwater
        )
        if not balls:
            await websocket.close(code=1008, reason="Replay history unavailable")
            return
        for event in balls:
            if event["seq"] != cursor + 1:
                await websocket.close(code=1008, reason="Replay sequence gap")
                return
            await send_event(websocket, event)
            cursor = event["seq"]

    while True:
        event = await subscriber.queue.get()
        if subscriber.overflow or event is None:
            await websocket.close(code=1013)
            return
        if event["type"] == "ball":
            if event["seq"] <= cursor:
                continue
            if event["seq"] != cursor + 1:
                await websocket.close(code=1011)
                return
            cursor = event["seq"]
        await send_event(websocket, event)

async def monitor_disconnect(websocket):
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, matchId: str, since: int = 0):
    await websocket.accept()

    if since < 0:
        await websocket.close(code=1008)
        return

    async with match_lock:
        bounds = await asyncio.to_thread(get_replay_bounds, matchId)

        if bounds is None:
            await websocket.close(code=1008, reason="Match unavailable")
            return

        highwater, earliest = bounds
        if since > highwater:
            await websocket.close(code=1008, reason="Invalid sequence")
            return

        if (
            since < highwater and
            (earliest is None or since < earliest - 1)
        ):
            await websocket.close(code=1008, reason="Replay history expired")
            return

        subscriber = hub.subscribe(matchId)

    sender = asyncio.create_task(
        stream_events(websocket, matchId, since, highwater, subscriber)
    )
    receiver = asyncio.create_task(monitor_disconnect(websocket))

    try:
        done, pending = await asyncio.wait(
            [sender, receiver],
            return_when=asyncio.FIRST_COMPLETED
        )
        for task in done:
            task.result()
    except (WebSocketDisconnect, RuntimeError):
        pass
    except asyncio.TimeoutError:
        with suppress(RuntimeError, WebSocketDisconnect):
            await websocket.close(code=1013)
    finally:
        hub.unsubscribe(matchId, subscriber)
        sender.cancel()
        receiver.cancel()
        await asyncio.gather(sender, receiver, return_exceptions=True)