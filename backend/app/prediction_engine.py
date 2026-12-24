from sqlalchemy import select, func, case
from .models import Prediction, Ball, User

BUCKETS = ["0-5", "6-10", "11+"]

def get_bucket(runs):
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"

def calculate_points(predicted, actual):
    difference = abs(BUCKETS.index(predicted) - BUCKETS.index(actual))
    return 10 if difference == 0 else 3 if difference == 1 else 0

def next_prediction_window(state, last_ball=None):
    cycle = state["cycle"]
    innings = state["innings"]

    if state["matchComplete"]:
        return {"cycle": cycle + 1, "innings": 1, "over": 1}

    if state["inningsComplete"]:
        return {"cycle": cycle, "innings": 2, "over": 1}

    over = state["legalBalls"] // 6 + 1

    if last_ball and last_ball["over"] == over:
        over += 1

    if over > 20:
        if innings == 1:
            return {"cycle": cycle, "innings": 2, "over": 1}
        return {"cycle": cycle + 1, "innings": 1, "over": 1}

    return {"cycle": cycle, "innings": innings, "over": over}

def get_match_window(db, match):
    last_ball = db.scalar(
        select(Ball).where(
            Ball.match_id == match.id,
            Ball.seq == match.seq
        )
    )

    return next_prediction_window(
        match.state,
        last_ball.payload if last_ball else None
    )

def serialize_prediction(prediction):
    return {
        "id": prediction.id,
        "cycle": prediction.cycle,
        "innings": prediction.innings,
        "over": prediction.over,
        "bucket": prediction.bucket,
        "status": prediction.status,
        "points": prediction.points,
        "actualRuns": prediction.actual_runs
    }

def settle_predictions(db, event):
    innings_complete = event["score"]["inningsComplete"]

    if not event["overCompleted"] and not innings_complete:
        return False

    match_id = event["matchId"]
    cycle = event["cycle"]
    innings = event["innings"]
    over = event["over"]

    previous_balls = db.scalars(
        select(Ball).where(
            Ball.match_id == match_id,
            Ball.cycle == cycle,
            Ball.innings == innings,
            Ball.over == over
        )
    ).all()

    actual_runs = sum(ball.payload["totalRuns"] for ball in previous_balls)
    actual_runs += event["totalRuns"]
    actual_bucket = get_bucket(actual_runs)

    predictions = db.scalars(
        select(Prediction).where(
            Prediction.match_id == match_id,
            Prediction.cycle == cycle,
            Prediction.innings == innings,
            Prediction.over == over,
            Prediction.status == "pending"
        )
    ).all()

    changed = bool(predictions)

    for prediction in predictions:
        prediction.actual_runs = actual_runs
        prediction.points = calculate_points(prediction.bucket, actual_bucket)
        prediction.status = "scored"

    if innings_complete:
        unplayed = db.scalars(
            select(Prediction).where(
                Prediction.match_id == match_id,
                Prediction.cycle == cycle,
                Prediction.innings == innings,
                Prediction.over > over,
                Prediction.status == "pending"
            )
        ).all()

        for prediction in unplayed:
            prediction.status = "void"

        changed = changed or bool(unplayed)

    return changed

def build_leaderboard(db, match_id):
    total_points = func.sum(Prediction.points)
    correct = func.sum(case((Prediction.points == 10, 1), else_=0))

    rows = db.execute(
        select(
            User.id,
            User.name,
            total_points.label("points"),
            func.count(Prediction.id).label("predictions"),
            correct.label("correct")
        )
        .join(Prediction, Prediction.user_id == User.id)
        .where(
            Prediction.match_id == match_id,
            Prediction.status == "scored"
        )
        .group_by(User.id, User.name)
        .order_by(total_points.desc(), correct.desc(), User.id.asc())
    ).all()

    return [
        {
            "rank": rank,
            "userId": row.id,
            "name": row.name,
            "points": row.points,
            "predictions": row.predictions,
            "correct": row.correct
        }
        for rank, row in enumerate(rows, start=1)
    ]