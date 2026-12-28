import asyncio
from types import SimpleNamespace
import pytest
from app import commentary, summaries

@pytest.mark.parametrize(
    "module,worker,processor,setting,interval",
    [
        (
            commentary, "commentary_worker",
            "process_commentary_batch",
            "ai_commentary_interval_seconds", 60
        ),
        (
            summaries, "summary_worker",
            "process_summary",
            "ai_summary_interval_seconds", 120
        )
    ]
)
def test_background_ai_limits(
    monkeypatch, module, worker, processor, setting, interval
):
    clock = 0
    calls = []

    class StopTest(Exception):
        pass

    async def fake_sleep(seconds):
        nonlocal clock
        clock += seconds
        if clock >= 300:
            raise StopTest()

    async def fake_process():
        calls.append(clock)

    monkeypatch.setattr(module, "asyncio", SimpleNamespace(
        get_running_loop=lambda: SimpleNamespace(time=lambda: clock),
        sleep=fake_sleep
    ))

    monkeypatch.setattr(
        module.hub, "has_viewers", lambda _: clock >= 30
    )
    monkeypatch.setattr(module, processor, fake_process)
    monkeypatch.setattr(module.settings, setting, interval)

    with pytest.raises(StopTest):
        asyncio.run(getattr(module, worker)())

    assert calls
    assert all(t >= 30 for t in calls)
    assert all(
        b - a >= interval
        for a, b in zip(calls, calls[1:])
    )