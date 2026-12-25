import random
from datetime import datetime, timezone

TEAMS = ["India", "Australia"]

PLAYERS = {
    "India": [
        "Rohit Sharma", "Shubman Gill", "Virat Kohli", "Suryakumar Yadav",
        "Hardik Pandya", "Ravindra Jadeja", "Axar Patel", "Kuldeep Yadav",
        "Mohammed Siraj", "Jasprit Bumrah", "Arshdeep Singh"
    ],
    "Australia": [
        "Travis Head", "David Warner", "Mitchell Marsh", "Steve Smith",
        "Glenn Maxwell", "Marcus Stoinis", "Matthew Wade", "Pat Cummins",
        "Mitchell Starc", "Adam Zampa", "Josh Hazlewood"
    ]
}

BOWLERS = {
    "India": ["Jasprit Bumrah", "Mohammed Siraj", "Arshdeep Singh",
              "Kuldeep Yadav", "Axar Patel"],
    "Australia": ["Mitchell Starc", "Pat Cummins", "Josh Hazlewood",
                  "Adam Zampa", "Glenn Maxwell"]
}

def initial_state(cycle=1, innings=1, first_innings=None):
    return {
        "cycle": cycle,
        "innings": innings,
        "runs": 0,
        "wickets": 0,
        "legalBalls": 0,
        "striker": 0,
        "nonStriker": 1,
        "nextBatter": 2,
        "freeHit": False,
        "firstInnings": first_innings,
        "target": first_innings["runs"] + 1 if first_innings else None,
        "inningsComplete": False,
        "matchComplete": False,
        "result": None
    }

def score_view(state):
    balls = state["legalBalls"]
    batting_team = TEAMS[state["innings"] - 1]
    bowling_team = TEAMS[2 - state["innings"]]
    return {
        "cycle": state["cycle"],
        "innings": state["innings"],
        "battingTeam": batting_team,
        "bowlingTeam": bowling_team,
        "runs": state["runs"],
        "wickets": state["wickets"],
        "legalBalls": balls,
        "overs": f"{balls // 6}.{balls % 6}",
        "runRate": round(state["runs"] * 6 / balls, 2) if balls else 0.0,
        "striker": PLAYERS[batting_team][state["striker"]],
        "nonStriker": PLAYERS[batting_team][state["nonStriker"]],
        "currentBowler": (
            BOWLERS[bowling_team][(balls // 6) % len(BOWLERS[bowling_team])]
            if not state["inningsComplete"] else None
        ),
        "target": state["target"],
        "firstInnings": state["firstInnings"],
        "inningsComplete": state["inningsComplete"],
        "matchComplete": state["matchComplete"],
        "result": state["result"]
    }

def rotate_strike(state):
    state["striker"], state["nonStriker"] = state["nonStriker"], state["striker"]
    
def generate_ball(previous_state, seq, match_id="demo", outcome=None):
    state = previous_state.copy()

    if state["inningsComplete"]:
        if state["innings"] == 1:
            state = initial_state(state["cycle"], 2, state["firstInnings"])
        else:
            state = initial_state(state["cycle"] + 1)

    batting_team = TEAMS[state["innings"] - 1]
    bowling_team = TEAMS[2 - state["innings"]]
    over = state["legalBalls"] // 6 + 1
    ball_number = state["legalBalls"] % 6 + 1
    batter = PLAYERS[batting_team][state["striker"]]
    bowler = BOWLERS[bowling_team][(over - 1) % 5]
    is_free_hit = state["freeHit"]

    if outcome is None:
        outcome = random.choices(
            ["0", "1", "2", "3", "4", "6", "W", "WD", "NB"],
            weights=[27, 30, 12, 2, 12, 5, 5, 5, 2]
        )[0]

    if is_free_hit and outcome == "W":
        outcome = "0"

    legal = outcome not in ("WD", "NB")
    wicket = outcome == "W"
    runs = int(outcome) if outcome.isdigit() else 0
    extras = 1 if not legal else 0
    total_runs = runs + extras

    state["runs"] += total_runs

    if legal:
        state["legalBalls"] += 1
        state["freeHit"] = False
    elif outcome == "NB":
        state["freeHit"] = True

    if runs % 2 == 1:
        rotate_strike(state)

    if wicket:
        state["wickets"] += 1
        if state["nextBatter"] < len(PLAYERS[batting_team]):
            state["striker"] = state["nextBatter"]
            state["nextBatter"] += 1

    over_completed = legal and state["legalBalls"] % 6 == 0

    if over_completed:
        rotate_strike(state)

    target_reached = state["target"] is not None and state["runs"] >= state["target"]

    state["inningsComplete"] = (
        state["legalBalls"] >= 120 or
        state["wickets"] >= 10 or
        target_reached
    )

    if state["inningsComplete"]:
        if state["innings"] == 1:
            state["firstInnings"] = {
                "team": batting_team,
                "runs": state["runs"],
                "wickets": state["wickets"],
                "overs": f'{state["legalBalls"] // 6}.{state["legalBalls"] % 6}'
            }
        else:
            state["matchComplete"] = True
            first_runs = state["firstInnings"]["runs"]
            if state["runs"] > first_runs:
                state["result"] = f"{batting_team} won by {10 - state['wickets']} wickets"
            elif state["runs"] < first_runs:
                state["result"] = f"{bowling_team} won by {first_runs - state['runs']} runs"
            else:
                state["result"] = "Match tied"

    event = {
        "type": "ball",
        "matchId": match_id,
        "seq": seq,
        "cycle": state["cycle"],
        "innings": state["innings"],
        "over": over,
        "ball": ball_number,
        "batter": batter,
        "bowler": bowler,
        "outcome": outcome,
        "runs": runs,
        "extras": extras,
        "totalRuns": total_runs,
        "wicket": wicket,
        "legal": legal,
        "freeHit": is_free_hit,
        "overCompleted": over_completed,
        "score": score_view(state),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    return state, event