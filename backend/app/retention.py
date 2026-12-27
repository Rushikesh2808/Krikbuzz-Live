import asyncio
import logging
from sqlalchemy import select, delete
from .database import SessionLocal
from .models import Match, Ball
from .config import settings

logger = logging.getLogger(__name__)

def prune_old_balls(match_id="demo"):
    with SessionLocal.begin() as db:
        match = db.get(Match, match_id)

        if match is None:
            return 0

        cutoff = match.seq - settings.ball_retention_limit
        current_cycle = match.state["cycle"]

        if cutoff <= 0:
            return 0

        candidates = (
            select(Ball.id)
            .where(
                Ball.match_id == match_id,
                Ball.seq <= cutoff,
                Ball.cycle < current_cycle - 1
            )
            .order_by(Ball.seq.asc())
            .limit(settings.retention_batch_size)
        )

        result = db.execute(
            delete(Ball)
            .where(Ball.id.in_(candidates))
            .execution_options(synchronize_session=False)
        )

        return result.rowcount

async def retention_worker():
    while True:
        await asyncio.sleep(settings.retention_interval_seconds)

        try:
            removed = await asyncio.to_thread(prune_old_balls)

            if removed:
                logger.info("Retention removed %s old deliveries", removed)

        except Exception:
            logger.exception("Database retention task failed")