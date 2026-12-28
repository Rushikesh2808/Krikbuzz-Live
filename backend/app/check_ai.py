import asyncio
from pydantic import BaseModel
from .ai_service import ai_service

class Probe(BaseModel):
    ok: bool

async def main():
    for provider in ("cloudflare", "groq", "gemini", "openrouter"):
        try:
            result, used = await ai_service.generate_json(
                "Return a JSON object with ok set to true.",
                {},
                Probe,
                providers=(provider,)
            )
            print(f"{used}: {'PASS' if result.ok else 'FAIL'}")
        except Exception as error:
            print(f"{provider}: FAILED ({type(error).__name__})")

if __name__ == "__main__":
    asyncio.run(main())