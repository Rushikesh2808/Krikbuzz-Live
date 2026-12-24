import pytest
from app.prediction_engine import get_bucket, calculate_points, next_prediction_window
from app.cricket import initial_state, generate_ball

@pytest.mark.parametrize("runs,bucket", [
    (0, "0-5"),
    (5, "0-5"),
    (6, "6-10"),
    (10, "6-10"),
    (11, "11+"),
    (36, "11+")
])
def test_bucket(runs, bucket):
    assert get_bucket(runs) == bucket

@pytest.mark.parametrize("predicted,actual,points", [
    ("0-5", "0-5", 10),
    ("6-10", "6-10", 10),
    ("11+", "11+", 10),
    ("0-5", "6-10", 3),
    ("6-10", "0-5", 3),
    ("6-10", "11+", 3),
    ("11+", "6-10", 3),
    ("0-5", "11+", 0),
    ("11+", "0-5", 0)
])
def test_points(predicted, actual, points):
    assert calculate_points(predicted, actual) == points

def test_initial_window():
    assert next_prediction_window(initial_state())["over"] == 1

def test_prediction_lock():
    state, event = generate_ball(initial_state(), 1, outcome="0")
    assert next_prediction_window(state, event)["over"] == 2

def test_wide_locks_over():
    state, event = generate_ball(initial_state(), 1, outcome="WD")
    assert next_prediction_window(state, event)["over"] == 2

def test_completed_over():
    state = initial_state()
    for seq in range(1, 7):
        state, event = generate_ball(state, seq, outcome="0")
    assert next_prediction_window(state, event)["over"] == 2

def test_new_cycle():
    state = initial_state()
    state["matchComplete"] = True
    state["inningsComplete"] = True
    window = next_prediction_window(state)
    assert window == {"cycle": 2, "innings": 1, "over": 1}