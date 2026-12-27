import asyncio
import pytest
from app.config import settings
from app.ai_service import AIService, AIUnavailable, AISafetyBlocked
from app.moderation import ModerationDecision, local_abuse_check
from app.rate_limiter import SlidingWindowLimiter

def test_rate_limit():
    limiter = SlidingWindowLimiter()

    for _ in range(5):
        assert limiter.check(1, now=0) == 0

    assert limiter.check(1, now=0) == 10
    assert limiter.check(2, now=0) == 0
    assert limiter.check(1, now=10) == 0

def test_local_abuse():
    assert local_abuse_check("You are an idiot") is True
    assert local_abuse_check("What a great innings!") is False

def test_provider_failover(monkeypatch):
    service = AIService()
    calls = []

    monkeypatch.setattr(settings, "gemini_api_key", "test")
    monkeypatch.setattr(settings, "groq_api_key", "test")

    async def fake_call(client, provider, system, payload):
        calls.append(provider)
        if provider == "gemini":
            raise TimeoutError()
        return '{"allowed": true}'

    monkeypatch.setattr(service, "_call", fake_call)

    async def run():
        result, provider = await service.generate_json(
            "Moderate", {}, ModerationDecision,
            providers=("gemini", "groq")
        )
        assert result.allowed is True
        assert provider == "groq"
        assert calls == ["gemini", "groq"]

        await service.generate_json(
            "Moderate", {}, ModerationDecision,
            providers=("gemini", "groq")
        )
        assert calls == ["gemini", "groq", "groq"]

    asyncio.run(run())

def test_invalid_json_failover(monkeypatch):
    service = AIService()

    monkeypatch.setattr(settings, "gemini_api_key", "test")
    monkeypatch.setattr(settings, "groq_api_key", "test")

    async def fake_call(client, provider, system, payload):
        if provider == "gemini":
            return '{"allowed": "yes"}'
        return '{"allowed": false}'

    monkeypatch.setattr(service, "_call", fake_call)

    result, provider = asyncio.run(
        service.generate_json(
            "Moderate", {}, ModerationDecision,
            providers=("gemini", "groq")
        )
    )
    assert result.allowed is False
    assert provider == "groq"

def test_both_providers_fail(monkeypatch):
    service = AIService()

    monkeypatch.setattr(settings, "gemini_api_key", "test")
    monkeypatch.setattr(settings, "groq_api_key", "test")

    async def fake_call(client, provider, system, payload):
        raise TimeoutError()

    monkeypatch.setattr(service, "_call", fake_call)

    with pytest.raises(AIUnavailable):
        asyncio.run(
            service.generate_json("Moderate", {}, ModerationDecision)
        )

def test_safety_rejection_not_bypassed(monkeypatch):
    service = AIService()
    calls = []

    monkeypatch.setattr(settings, "gemini_api_key", "test")
    monkeypatch.setattr(settings, "groq_api_key", "test")

    async def fake_call(client, provider, system, payload):
        calls.append(provider)
        raise AISafetyBlocked()

    monkeypatch.setattr(service, "_call", fake_call)

    with pytest.raises(AISafetyBlocked):
        asyncio.run(
            service.generate_json(
                "Moderate", {}, ModerationDecision,
                providers=("gemini", "groq")
            )
        )

    assert calls == ["gemini"]