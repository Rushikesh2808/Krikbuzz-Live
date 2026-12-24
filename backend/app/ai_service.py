import asyncio
import json
import logging
import time
import httpx
from pydantic import BaseModel
from .config import settings

logger = logging.getLogger(__name__)

class AIUnavailable(Exception):
    pass

class AISafetyBlocked(Exception):
    pass

class AIService:
    def __init__(self):
        self.disabled_until = {}
        self.slots = asyncio.Semaphore(4)

    async def _gemini(self, client, system, payload):
        model = settings.gemini_model.removeprefix("models/")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

        response = await client.post(
            url,
            headers={"x-goog-api-key": settings.gemini_api_key},
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"parts": [{"text": payload}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "maxOutputTokens": 1024
                }
            }
        )
        response.raise_for_status()
        data = response.json()

        block = data.get("promptFeedback", {}).get("blockReason")
        if block and block != "BLOCK_REASON_UNSPECIFIED":
            raise AISafetyBlocked()

        candidate = data["candidates"][0]
        if candidate.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST"):
            raise AISafetyBlocked()

        return "".join(
            part.get("text", "")
            for part in candidate["content"]["parts"]
            if not part.get("thought", False)
        )

    async def _groq(self, client, system, payload):
        body = {
            "model": settings.groq_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": payload}
            ],
            "response_format": {"type": "json_object"},
            "max_completion_tokens": 1024
        }

        if settings.groq_model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = "low"

        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            json=body
        )
        response.raise_for_status()
        choice = response.json()["choices"][0]

        if choice.get("finish_reason") == "content_filter":
            raise AISafetyBlocked()

        return choice["message"]["content"]

    async def _call(self, client, provider, system, payload):
        if provider == "gemini":
            return await self._gemini(client, system, payload)
        return await self._groq(client, system, payload)

    async def generate_json(self, instruction, payload, schema, providers=("gemini", "groq"), validator=None):        
        system = (
            instruction +
            "\nReturn only valid JSON matching this schema:\n" +
            json.dumps(schema.model_json_schema())
        )
        data = json.dumps(payload, ensure_ascii=False)

        try:
            await asyncio.wait_for(self.slots.acquire(), timeout=2)
        except asyncio.TimeoutError:
            raise AIUnavailable("AI service busy")

        try:
            async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
                for provider in providers:
                    key = getattr(settings, f"{provider}_api_key", "")
                    if not key or time.monotonic() < self.disabled_until.get(provider, 0):
                        continue

                    try:
                        raw = await asyncio.wait_for(
                            self._call(client, provider, system, data),
                            timeout=settings.ai_timeout_seconds
                        )
                        result = schema.model_validate_json(raw, strict=True)
                        if validator is not None and not validator(result):
                            raise ValueError("AI response failed factual validation")
                        self.disabled_until.pop(provider, None)
                        return result, provider

                    except AISafetyBlocked:
                        raise

                    except Exception as error:
                        self.disabled_until[provider] = time.monotonic() + settings.ai_cooldown_seconds
                        if isinstance(error, httpx.HTTPStatusError):
                            logger.warning("AI provider %s failed: HTTP %s", provider, error.response.status_code)
                        else:
                            logger.warning("AI provider %s failed: %s", provider, type(error).__name__)

            raise AIUnavailable("All AI providers unavailable")

        finally:
            self.slots.release()

ai_service = AIService()