from __future__ import annotations

import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

# --- Groq (vision + structured extraction) ---
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL = os.environ.get("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")

# --- Mistral direct (classification, reasoning, validation) ---
MISTRAL_BASE_URL = "https://api.mistral.ai/v1"
MISTRAL_MODEL = os.environ.get("MISTRAL_MODEL", "mistral-small-latest")

# Tasks routed to Groq; everything else goes to Mistral
GROQ_TASKS = {"vision", "extraction"}


class GroqClient:
    def __init__(self) -> None:
        api_key = os.environ["GROQ_API_KEY"]
        self.http = httpx.AsyncClient(
            base_url=GROQ_BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=60.0,
        )

    async def complete(
        self,
        model: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 2048,
        temperature: float = 0.1,
    ) -> str:
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        response = await self.http.post("/chat/completions", json=payload)
        if response.is_error:
            raise httpx.HTTPError(f"Groq {response.status_code} model={model}: {response.text}")
        return response.json()["choices"][0]["message"]["content"]

    async def close(self) -> None:
        await self.http.aclose()


class MistralClient:
    def __init__(self) -> None:
        api_key = os.environ["MISTRAL_API_KEY"]
        self.http = httpx.AsyncClient(
            base_url=MISTRAL_BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=60.0,
        )

    async def complete(
        self,
        model: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 2048,
        temperature: float = 0.1,
    ) -> str:
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        response = await self.http.post("/chat/completions", json=payload)
        if response.is_error:
            raise httpx.HTTPError(f"Mistral {response.status_code} model={model}: {response.text}")
        return response.json()["choices"][0]["message"]["content"]

    async def close(self) -> None:
        await self.http.aclose()


class InferenceRouter:
    """Routes inference tasks to Groq or Mistral based on task type."""

    def __init__(self) -> None:
        self._groq = GroqClient()
        self._mistral = MistralClient()

    async def complete(
        self,
        task: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 2048,
        temperature: float = 0.1,
        model_override: str | None = None,
    ) -> str:
        if task in GROQ_TASKS:
            model = model_override or GROQ_MODEL
            return await self._groq.complete(model, messages, max_tokens, temperature)
        else:
            model = model_override or MISTRAL_MODEL
            return await self._mistral.complete(model, messages, max_tokens, temperature)

    async def complete_with_image(
        self,
        task: str,
        prompt: str,
        image_base64: str | list[str],
        mime_type: str = "image/jpeg",
        max_tokens: int = 2048,
    ) -> str:
        images = [image_base64] if isinstance(image_base64, str) else image_base64
        content: list[dict] = [{"type": "text", "text": prompt}]
        for img in images:
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{img}"},
            })
        messages = [{"role": "user", "content": content}]
        return await self.complete(task, messages, max_tokens=max_tokens)

    async def close(self) -> None:
        await self._groq.close()
        await self._mistral.close()


_client: InferenceRouter | None = None


def get_client() -> InferenceRouter:
    global _client
    if _client is None:
        _client = InferenceRouter()
    return _client
