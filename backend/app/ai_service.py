import asyncio
import json
import logging
import time
import httpx
from pydantic import BaseModel, ValidationError
from .config import settings
from email.utils import parsedate_to_datetime

logger = logging.getLogger(__name__)

class AIUnavailable(Exception):
    pass

class AISafetyBlocked(Exception):
    pass

class AIResponseInvalid(Exception):
    pass

class AIService:
    def __init__(self):
        self.disabled_until = {}
        self.slots = asyncio.Semaphore(4)
        self.rate_limit_hits = {}
        self.task_disabled_until = {}

    def _get_cooldown(self, provider, error):
        cooldown = settings.ai_cooldown_seconds

        if isinstance(error, httpx.HTTPStatusError):
            status = error.response.status_code

            if status == 429:
                hits = self.rate_limit_hits.get(provider, 0) + 1
                self.rate_limit_hits[provider] = hits

                cooldown = max(cooldown, min(60 * 2 ** min(hits - 1, 4), 900))

                retry_after = error.response.headers.get("Retry-After")

                if retry_after:
                    try:
                        cooldown = max(cooldown, float(retry_after))
                    except ValueError:
                        try:
                            retry_time = parsedate_to_datetime(retry_after)
                            cooldown = max(cooldown, retry_time.timestamp() - time.time())
                        except (ValueError, TypeError, OverflowError):
                            pass

        return cooldown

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
        if provider == "groq":
            return await self._groq(client, system, payload)
        if provider == "openrouter":
            return await self._openrouter(client, system, payload)
        if provider == "cloudflare":
            return await self._cloudflare(client, system, payload)

        raise ValueError(f"Unknown AI provider: {provider}")

    async def generate_json(self,
            instruction, payload, schema,
            providers=("cloudflare", "groq", "gemini","openrouter"),
            validator=None):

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
                    if provider == "cloudflare":
                        key = settings.cloudflare_api_token if settings.cloudflare_account_id else ""
                    else:
                        key = getattr(settings, f"{provider}_api_key", "")
                    if not key or time.monotonic() < self.disabled_until.get(provider, 0):
                        continue

                    task_key = (provider, schema.__name__)

                    if time.monotonic() < self.task_disabled_until.get(task_key, 0):
                        continue

                    try:
                        raw = await asyncio.wait_for(
                            self._call(client, provider, system, data),
                            timeout=settings.ai_timeout_seconds
                        )
                        result = schema.model_validate_json(raw, strict=True)
                        if validator is not None and not validator(result):
                            raise AIResponseInvalid("AI response failed factual validation")
                        if time.monotonic() >= self.disabled_until.get(provider, 0):
                            self.disabled_until.pop(provider, None)
                            self.rate_limit_hits.pop(provider, None)

                        return result, provider

                    except AISafetyBlocked:
                        raise

                    except (ValidationError, AIResponseInvalid) as error:
                        self.task_disabled_until[task_key] = time.monotonic() + settings.ai_cooldown_seconds
                        logger.warning(
                            "AI provider %s failed validation for %s: %s",
                            provider, schema.__name__, type(error).__name__
                        )
                        continue

                    except Exception as error:
                        cooldown = self._get_cooldown(provider, error)

                        self.disabled_until[provider] = max(
                            self.disabled_until.get(provider, 0),
                            time.monotonic() + cooldown
                        )

                        logger.warning(
                            "AI provider %s cooling down for %.0f seconds",
                            provider, cooldown
                        )
                        if isinstance(error, httpx.HTTPStatusError):
                            logger.warning("AI provider %s failed: HTTP %s", provider, error.response.status_code)
                        else:
                            logger.warning("AI provider %s failed: %s", provider, type(error).__name__)

            raise AIUnavailable("All AI providers unavailable")

        finally:
            self.slots.release()

    async def _openrouter(self, client, system, payload):
        if (
            settings.openrouter_model != "openrouter/free"
            and not settings.openrouter_model.endswith(":free")
        ):
            raise ValueError("Only free OpenRouter models are permitted")
        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
            json={
                "model": settings.openrouter_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": payload}
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": 1024
            }
        )

        response.raise_for_status()
        choice = response.json()["choices"][0]

        if choice.get("finish_reason") == "content_filter":
            raise AISafetyBlocked()

        return choice["message"]["content"]

    async def _cloudflare(self, client, system, payload):
        url = (
            f"https://api.cloudflare.com/client/v4/accounts/"
            f"{settings.cloudflare_account_id}/ai/run/"
            f"{settings.cloudflare_model}"
        )

        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.cloudflare_api_token}"},
            json={
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": payload}
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": 1024
            }
        )

        response.raise_for_status()
        data = response.json()

        if not data.get("success"):
            raise ValueError("Cloudflare AI request failed")

        result = data["result"]

        if "choices" in result:
            choice = result["choices"][0]

            if choice.get("finish_reason") == "content_filter":
                raise AISafetyBlocked()

            return choice["message"]["content"]

        content = result["response"]
        return json.dumps(content) if isinstance(content, dict) else content

ai_service = AIService()