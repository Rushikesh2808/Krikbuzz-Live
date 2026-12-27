"""Opt-in Web Push alerts for newly committed wickets in the demo match."""
import asyncio
import base64
import hashlib
import json
import logging
import re
import threading
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, Text, func, select
from sqlalchemy.orm import Mapped, mapped_column

from .config import settings
from .database import Base, SessionLocal
from .models import User
from .security import get_current_user

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/api/notifications", tags=["Wicket notifications"])
queue = asyncio.Queue(maxsize=16)
write_lock = threading.Lock()
last_queued_seq = 0
MAX_SUBSCRIPTIONS = 30
MAX_PER_USER = 3
MAX_JOB_AGE = 45

# Limit outbound requests to known browser push services.
# This first version supports Chrome/FCM and Firefox/Mozilla endpoints.
PUSH_PATHS = {
    "fcm.googleapis.com": ("/fcm/send/",),
    "updates.push.services.mozilla.com": ("/wpush/", "/push/"),
}


class PushDevice(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    endpoint: Mapped[str] = mapped_column(Text)
    p256dh: Mapped[str] = mapped_column(String(128))
    auth: Mapped[str] = mapped_column(String(64))


class PushKeys(BaseModel):
    p256dh: str = Field(min_length=1, max_length=128)
    auth: str = Field(min_length=1, max_length=64)


class SubscriptionRequest(BaseModel):
    endpoint: str = Field(min_length=1, max_length=2048)
    keys: PushKeys


class UnsubscribeRequest(BaseModel):
    endpoint: str = Field(min_length=1, max_length=2048)


def configured():
    return bool(settings.push_enabled and settings.vapid_public_key
                and settings.vapid_private_key and settings.vapid_subject)


def allowed_endpoint(endpoint):
    if not endpoint.isascii() or any(ord(c) <= 32 for c in endpoint):
        return False
    try:
        parsed = urlsplit(endpoint)
        paths = PUSH_PATHS.get(parsed.netloc, ())
        return (parsed.scheme == "https" and bool(paths)
                and any(parsed.path.startswith(p) and len(parsed.path) > len(p)
                        for p in paths)
                and not parsed.query and not parsed.fragment
                and not re.search(r"[/\\]\.{1,2}(?:[/\\]|$)|%|\\", parsed.path))
    except ValueError:
        return False


def decode_key(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", value):
        raise ValueError("Invalid base64url")
    raw = value.rstrip("=")
    return base64.b64decode(raw + "=" * (-len(raw) % 4), altchars=b"-_", validate=True)


def valid_keys(keys):
    try:
        from cryptography.hazmat.primitives.asymmetric import ec
        public = decode_key(keys.p256dh)
        if len(public) != 65 or public[0] != 4 or len(decode_key(keys.auth)) != 16:
            return False
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public)
        return True
    except (ValueError, ImportError):
        return False


def subscription_id(endpoint):
    return hashlib.sha256(endpoint.encode()).hexdigest()


@router.get("/public-key")
def public_key():
    if not configured():
        raise HTTPException(503, "Wicket notifications are not configured")
    return {"publicKey": settings.vapid_public_key}


@router.post("/subscribe", status_code=201)
def subscribe(data: SubscriptionRequest, user: User = Depends(get_current_user)):
    if not configured():
        raise HTTPException(503, "Wicket notifications are not configured")
    if not allowed_endpoint(data.endpoint) or not valid_keys(data.keys):
        raise HTTPException(422, "Invalid or unsupported browser push subscription")

    ident = subscription_id(data.endpoint)
    with write_lock, SessionLocal.begin() as db:
        existing = db.get(PushDevice, ident)
        if existing:
            if existing.user_id != user.id:
                raise HTTPException(409, "This browser subscription is already registered")
            existing.p256dh = data.keys.p256dh
            existing.auth = data.keys.auth
        else:
            total = db.scalar(select(func.count()).select_from(PushDevice))
            owned = db.scalar(select(func.count()).select_from(PushDevice)
                              .where(PushDevice.user_id == user.id))
            if total >= MAX_SUBSCRIPTIONS or owned >= MAX_PER_USER:
                raise HTTPException(429, "Notification subscription limit reached")
            db.add(PushDevice(id=ident, user_id=user.id, endpoint=data.endpoint,
                              p256dh=data.keys.p256dh, auth=data.keys.auth))
    return {"subscribed": True}


@router.post("/unsubscribe")
def unsubscribe(data: UnsubscribeRequest, user: User = Depends(get_current_user)):
    with write_lock, SessionLocal.begin() as db:
        item = db.get(PushDevice, subscription_id(data.endpoint))
        if item and item.user_id == user.id:
            db.delete(item)
    return {"subscribed": False}


def enqueue_wicket(event):
    """Non-blocking; call only after persistence and existing ball broadcast."""
    global last_queued_seq
    if not configured() or event.get("matchId") != "demo" or not event.get("wicket"):
        return
    seq = event["seq"]
    if seq <= last_queued_seq:
        return
    score = event["score"]
    payload = {
        "title": "WICKET! • Krikbuzz Live",
        "body": (f'{event["bowler"]} dismisses {event["batter"]}! '
                 f'{score["battingTeam"]} {score["runs"]}/{score["wickets"]} '
                 f'({score["overs"]} overs)'),
        "tag": f"demo-wicket-{seq}"
    }
    try:
        queue.put_nowait((time.monotonic(), payload))
        last_queued_seq = seq
    except asyncio.QueueFull:
        logger.warning("Wicket alert queue full; alert skipped")


def load_subscriptions():
    with SessionLocal() as db:
        rows = db.scalars(select(PushDevice).limit(MAX_SUBSCRIPTIONS)).all()
        return [(row.id, {"endpoint": row.endpoint, "keys": {
            "p256dh": row.p256dh, "auth": row.auth
        }}) for row in rows]


def remove_expired(ident):
    with write_lock, SessionLocal.begin() as db:
        row = db.get(PushDevice, ident)
        if row:
            db.delete(row)


def send_one(ident, subscription, payload):
    # Import optional push dependencies only in the isolated worker path.
    import requests
    from pywebpush import WebPushException, webpush

    class NoRedirectSession(requests.Session):
        def post(self, url, **kwargs):
            kwargs["allow_redirects"] = False
            return super().post(url, **kwargs)

    if not allowed_endpoint(subscription["endpoint"]):
        return
    try:
        with NoRedirectSession() as session:
            response = webpush(
                subscription_info=subscription,
                data=json.dumps(payload, ensure_ascii=False),
                vapid_private_key=settings.vapid_private_key,
                vapid_claims={"sub": settings.vapid_subject},
                ttl=60, timeout=4, requests_session=session
            )
            if 200 <= response.status_code < 300:
                logger.info("Wicket alert accepted: %s", payload["tag"])
            else:
                logger.warning("Wicket push rejected: HTTP %s", response.status_code)
    except WebPushException as exc:
        code = getattr(exc, "status_code", None)
        if code is None and exc.response is not None:
            code = exc.response.status_code
        if code in (404, 410):
            remove_expired(ident)
        else:
            logger.warning("Wicket push failed: HTTP %s", code)
    except Exception as exc:
        # Do not log endpoint URLs, subscription keys or credentials.
        logger.warning("Wicket push failed: %s", type(exc).__name__)


async def notification_worker():
    while True:
        created, payload = await queue.get()
        try:
            if not configured() or time.monotonic() - created > MAX_JOB_AGE:
                continue
            devices = await asyncio.to_thread(load_subscriptions)
            # Three concurrent sends, no database transaction held during HTTP.
            for offset in range(0, len(devices), 3):
                if time.monotonic() - created > MAX_JOB_AGE:
                    break
                await asyncio.gather(*(
                    asyncio.to_thread(send_one, ident, sub, payload)
                    for ident, sub in devices[offset:offset + 3]
                ))
        except Exception as exc:
            logger.warning("Wicket notification worker: %s", type(exc).__name__)
        finally:
            queue.task_done()
