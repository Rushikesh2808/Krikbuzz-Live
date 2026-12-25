from sqlalchemy import select
from .database import SessionLocal
from .models import Match, Ball
from .cricket import score_view
from .commentary import ball_to_event

def overs_display(balls):
    return f"{balls // 6}.{balls % 6}"

def build_scorecard(events, score):
    innings_data = {}

    for event in events:
        innings = event["innings"]
        current_score = event["score"]

        entry = innings_data.setdefault(innings, {
            "innings": innings,
            "team": current_score["battingTeam"],
            "bowlingTeam": current_score["bowlingTeam"],
            "score": {},
            "batters": {},
            "bowlers": {}
        })

        entry["score"] = current_score

        batter = entry["batters"].setdefault(event["batter"], {
            "name": event["batter"],
            "runs": 0,
            "balls": 0,
            "fours": 0,
            "sixes": 0,
            "dismissed": False
        })

        batter["runs"] += event["runs"]
        batter["balls"] += int(event["legal"])
        batter["fours"] += int(event["outcome"] == "4")
        batter["sixes"] += int(event["outcome"] == "6")

        if event["wicket"]:
            batter["dismissed"] = True

        bowler = entry["bowlers"].setdefault(event["bowler"], {
            "name": event["bowler"],
            "legalBalls": 0,
            "runs": 0,
            "wickets": 0
        })

        bowler["legalBalls"] += int(event["legal"])
        bowler["runs"] += event["totalRuns"]
        bowler["wickets"] += int(event["wicket"])

    result = []

    for entry in innings_data.values():
        batters = list(entry["batters"].values())
        bowlers = list(entry["bowlers"].values())

        for batter in batters:
            batter["strikeRate"] = (
                round(batter["runs"] * 100 / batter["balls"], 2)
                if batter["balls"] else 0
            )

        for bowler in bowlers:
            balls = bowler["legalBalls"]
            bowler["overs"] = overs_display(balls)
            bowler["economy"] = (
                round(bowler["runs"] * 6 / balls, 2) if balls else 0
            )

        result.append({
            **entry,
            "batters": batters,
            "bowlers": bowlers
        })

    return {"score": score, "innings": result}

def get_match_snapshot(match_id):
    with SessionLocal() as db:
        match = db.get(Match, match_id)

        if match is None:
            return None

        seq = match.seq
        cycle = match.state["cycle"]
        score = score_view(match.state)

        balls = db.scalars(
            select(Ball)
            .where(
                Ball.match_id == match_id,
                Ball.cycle == cycle,
                Ball.seq <= seq
            )
            .order_by(Ball.seq.asc())
        ).all()

        events = [ball_to_event(ball) for ball in balls]
        card = build_scorecard(events, score)

        innings_events = [
            event for event in events
            if event["innings"] == score["innings"]
        ]
        current_over = (
            innings_events[-1]["over"]
            if score["inningsComplete"] and innings_events
            else min(20, score["legalBalls"] // 6 + 1)
        )

        card.update({
            "matchId": match_id,
            "cycle": cycle,
            "seq": seq,
            "recentBalls": events[-30:],
            "currentOverBalls": [
                event for event in innings_events
                if event["over"] == current_over
            ]
        })

        return card, events