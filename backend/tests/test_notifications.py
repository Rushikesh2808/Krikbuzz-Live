import asyncio
from app import notifications as n


def test_endpoint_allowlist():
    assert n.allowed_endpoint("https://fcm.googleapis.com/fcm/send/test-token")
    assert n.allowed_endpoint("https://updates.push.services.mozilla.com/wpush/v2/token")
    for url in (
        "http://fcm.googleapis.com/fcm/send/token",
        "https://example.org/fcm/send/token",
        "https://fcm.googleapis.com.evil.org/fcm/send/token",
        "https://fcm.googleapis.com@evil.org/fcm/send/token",
        "https://127.0.0.1/fcm/send/token",
        "https://fcm.googleapis.com:444/fcm/send/token",
        "https://fcm.googleapis.com/fcm/send/../admin",
        "https://fcm.googleapis.com/fcm/send/%2e%2e/admin",
    ):
        assert not n.allowed_endpoint(url)


def test_queue_only_once_for_confirmed_demo_wicket(monkeypatch):
    monkeypatch.setattr(n, "configured", lambda: True)
    monkeypatch.setattr(n, "queue", asyncio.Queue(maxsize=2))
    monkeypatch.setattr(n, "last_queued_seq", 0)
    event = {"matchId": "demo", "seq": 10, "wicket": True,
             "batter": "Travis Head", "bowler": "Jasprit Bumrah",
             "score": {"battingTeam": "Australia", "runs": 50,
                       "wickets": 2, "overs": "5.2"}}
    n.enqueue_wicket({**event, "wicket": False})
    n.enqueue_wicket({**event, "matchId": "other"})
    assert n.queue.empty()
    n.enqueue_wicket(event)
    n.enqueue_wicket(event)
    assert n.queue.qsize() == 1
    _, payload = n.queue.get_nowait()
    assert payload["tag"] == "demo-wicket-10"
    assert "50/2" in payload["body"]


def test_disabled_and_full_queue(monkeypatch):
    monkeypatch.setattr(n, "queue", asyncio.Queue(maxsize=1))
    monkeypatch.setattr(n, "last_queued_seq", 0)
    event = {"matchId": "demo", "seq": 10, "wicket": True,
             "batter": "A", "bowler": "B",
             "score": {"battingTeam": "Australia", "runs": 0,
                       "wickets": 1, "overs": "0.1"}}
    monkeypatch.setattr(n, "configured", lambda: False)
    n.enqueue_wicket(event)
    assert n.queue.empty()
    monkeypatch.setattr(n, "configured", lambda: True)
    n.enqueue_wicket(event)
    n.enqueue_wicket({**event, "seq": 11})
    assert n.queue.qsize() == 1
