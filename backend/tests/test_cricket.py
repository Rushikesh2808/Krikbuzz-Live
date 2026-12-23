from app.cricket import initial_state, generate_ball, score_view

def test_boundary():
    state, event = generate_ball(initial_state(), 1, outcome="4")
    assert state["runs"] == 4
    assert state["legalBalls"] == 1
    assert event["seq"] == 1

def test_wide_ball():
    state, event = generate_ball(initial_state(), 1, outcome="WD")
    assert state["runs"] == 1
    assert state["legalBalls"] == 0
    assert event["legal"] is False

def test_no_ball():
    state, event = generate_ball(initial_state(), 1, outcome="NB")
    assert state["runs"] == 1
    assert state["legalBalls"] == 0
    assert state["freeHit"] is True

def test_wicket():
    state, event = generate_ball(initial_state(), 1, outcome="W")
    assert state["wickets"] == 1
    assert event["wicket"] is True

def test_strike_rotation():
    state, _ = generate_ball(initial_state(), 1, outcome="1")
    assert state["striker"] == 1
    assert state["nonStriker"] == 0

def test_over_completion():
    state = initial_state()
    for seq in range(1, 7):
        state, event = generate_ball(state, seq, outcome="0")
    assert score_view(state)["overs"] == "1.0"
    assert event["overCompleted"] is True

def test_run_rate():
    state = initial_state()
    state["runs"] = 124
    state["legalBalls"] = 86
    assert score_view(state)["runRate"] == 8.65

def test_innings_change():
    state = initial_state()
    state["legalBalls"] = 119
    state, _ = generate_ball(state, 120, outcome="4")
    assert state["inningsComplete"] is True
    state, event = generate_ball(state, 121, outcome="1")
    assert state["innings"] == 2
    assert state["target"] == 5
    assert event["seq"] == 121

def test_free_hit():
    state, _ = generate_ball(initial_state(), 1, outcome="NB")
    state, event = generate_ball(state, 2, outcome="W")
    assert state["wickets"] == 0
    assert event["wicket"] is False