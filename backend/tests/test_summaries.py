from app.cricket import initial_state, generate_ball
from app.summaries import summary_candidates, SummaryResult, validate_summary

def sample_innings():
    state = initial_state()
    events = []

    for seq, outcome in enumerate(["4", "6"] + ["W"] * 10, start=1):
        state, event = generate_ball(state, seq, outcome=outcome)
        events.append(event)

    return events

def test_summary_candidates():
    candidates = summary_candidates(sample_innings())

    assert len(candidates) == 5
    assert "10/10" in candidates[0]
    assert "10 runs" in candidates[1]

def test_valid_summary():
    candidates = summary_candidates(sample_innings())
    result = SummaryResult(highlights=candidates[:3])

    assert validate_summary(result, candidates)

def test_hallucinated_summary():
    candidates = summary_candidates(sample_innings())
    result = SummaryResult(highlights=[
        candidates[0],
        candidates[1],
        "Virat Kohli scored 500 runs."
    ])

    assert not validate_summary(result, candidates)

def test_duplicate_highlights():
    candidates = summary_candidates(sample_innings())
    result = SummaryResult(highlights=[
        candidates[0],
        candidates[1],
        candidates[1]
    ])

    assert not validate_summary(result, candidates)

def test_missing_final_score():
    candidates = summary_candidates(sample_innings())
    result = SummaryResult(highlights=candidates[1:4])

    assert not validate_summary(result, candidates)