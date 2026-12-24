import asyncio
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .database import SessionLocal, get_db
from .models import Match, Prediction, User
from .schemas import PredictionRequest
from .security import get_current_user
from .simulator import match_lock
from .prediction_engine import get_match_window, serialize_prediction, build_leaderboard

router = APIRouter(prefix="/api/matches", tags=["Predictions"])

def save_prediction(match_id, user_id, data):
    with SessionLocal.begin() as db:
        match = db.scalar(
            select(Match).where(Match.id == match_id).with_for_update()
        )

        if match is None:
            raise HTTPException(status_code=404, detail="Match not found")

        window = get_match_window(db, match)

        if (
            data.innings != window["innings"] or
            data.over != window["over"] or
            (data.cycle is not None and data.cycle != window["cycle"])
        ):
            raise HTTPException(
                status_code=409,
                detail="Prediction window is closed or invalid"
            )

        existing = db.scalar(
            select(Prediction).where(
                Prediction.user_id == user_id,
                Prediction.match_id == match_id,
                Prediction.cycle == window["cycle"],
                Prediction.innings == data.innings,
                Prediction.over == data.over
            )
        )

        if existing:
            raise HTTPException(status_code=409, detail="Prediction already submitted")

        prediction = Prediction(
            user_id=user_id,
            match_id=match_id,
            cycle=window["cycle"],
            innings=data.innings,
            over=data.over,
            bucket=data.bucket
        )

        db.add(prediction)
        try:
            db.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="Prediction already submitted")

        return serialize_prediction(prediction)

@router.post("/{match_id}/predictions", status_code=201)
async def submit_prediction(
    match_id: str,
    data: PredictionRequest,
    user: User = Depends(get_current_user)
):
    async with match_lock:
        return await asyncio.to_thread(
            save_prediction, match_id, user.id, data
        )

@router.get("/{match_id}/leaderboard")
def leaderboard(match_id: str, db: Session = Depends(get_db)):
    if db.get(Match, match_id) is None:
        raise HTTPException(status_code=404, detail="Match not found")

    return {"leaderboard": build_leaderboard(db, match_id)}

@router.get("/{match_id}/predictions/me")
def my_predictions(
    match_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    predictions = db.scalars(
        select(Prediction)
        .where(
            Prediction.match_id == match_id,
            Prediction.user_id == user.id
        )
        .order_by(Prediction.id.desc())
        .limit(20)
    ).all()

    return {"predictions": [serialize_prediction(p) for p in predictions]}
    