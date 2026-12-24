from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import get_db
from .models import Match, Ball, User
from .cricket import score_view
from .simulator import produce_ball
from .security import require_admin
from .prediction_engine import get_match_window
from .commentary import ball_to_event

router = APIRouter(prefix="/api/matches", tags=["Matches"])

@router.get("")
def get_matches(db: Session = Depends(get_db)):
    matches = db.scalars(select(Match)).all()
    return {
        "matches": [
            {
                "id": match.id,
                "name": match.name,
                "status": "live",
                "seq": match.seq,
                "score": score_view(match.state),
                "predictionWindow": get_match_window(db, match)
            }
            for match in matches
        ]
    }

@router.get("/{match_id}/balls")
def get_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    db: Session = Depends(get_db)
):
    if db.get(Match, match_id) is None:
        raise HTTPException(status_code=404, detail="Match not found")
    balls = db.scalars(
        select(Ball)
        .where(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
    ).all()
    return {"balls": [ball_to_event(ball) for ball in balls]}

@router.post("/{match_id}/simulate")
async def simulate(match_id: str, admin: User = Depends(require_admin)):
    if match_id != "demo":
        raise HTTPException(status_code=404, detail="Match not found")
    return await produce_ball(match_id)