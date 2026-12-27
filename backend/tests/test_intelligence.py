from app.cricket import initial_state, generate_ball, score_view
from app.statistics import build_scorecard
from app.match_qa import AskIntent, ground_answer, fallback_intent, REFUSAL
from app.commentary import commentary_options, CommentaryBatch, validate_commentaries

def sample_match():
    state = initial_state()
    events = []

    for seq, outcome in enumerate(["4", "6", "0", "0", "0", "0"], start=1):
        state, event = generate_ball(state, seq, outcome=outcome)
        events.append(event)

    return build_scorecard(events, score_view(state)), events

def test_batting_statistics():
    card, _ = sample_match()
    batter = card["innings"][0]["batters"][0]

    assert batter["runs"] == 10
    assert batter["balls"] == 6
    assert batter["fours"] == 1
    assert batter["sixes"] == 1

def test_grounded_top_scorer():
    card, events = sample_match()
    answer = ground_answer(AskIntent(metric="top_scorer"), card, events)

    assert "Rohit Sharma" in answer
    assert "10 runs" in answer

def test_grounded_over_runs():
    card, events = sample_match()

    answer = ground_answer(
        AskIntent(metric="last_overs", overs=1),
        card,
        events
    )

    assert "10 runs" in answer

def test_unsupported_question():
    card, events = sample_match()

    answer = ground_answer(
        AskIntent(metric="unsupported"),
        card,
        events
    )

    assert answer == REFUSAL

def test_unknown_player():
    card, events = sample_match()
    answer = ground_answer(
        AskIntent(metric="player_stats", player="Unknown Player"),
        card,
        events
    )
    assert answer == "The player could not be identified unambiguously."

def test_valid_commentary():
    _, event = generate_ball(initial_state(), 1, outcome="4")

    result = CommentaryBatch(items=[
        {"seq": 1, "line": commentary_options(event)[0]}
    ])

    assert validate_commentaries(result, [event])

def test_hallucinated_commentary():
    _, event = generate_ball(initial_state(), 1, outcome="4")

    result = CommentaryBatch(items=[
        {"seq": 1, "line": "Rohit Sharma scored 500 runs."}
    ])

    assert not validate_commentaries(result, [event])

def test_duplicate_commentary():
    _, event = generate_ball(initial_state(), 1, outcome="4")
    line = commentary_options(event)[0]

    result = CommentaryBatch(items=[
        {"seq": 1, "line": line},
        {"seq": 1, "line": line}
    ])

    assert not validate_commentaries(result, [event])

def test_qa_fallback():
    intent = fallback_intent("Who is the top scorer?")
    assert intent.metric == "top_scorer"