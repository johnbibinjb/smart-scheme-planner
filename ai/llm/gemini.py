"""Gemini REST adapter with bounded retries and strict JSON parsing.

The Google Gen AI SDK is not required: the approved Gemini API is called through
HTTPS. This keeps the backend small and makes timeout/retry behaviour explicit.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable

import httpx

from ai.config import AIConfig
from ai.errors import ProviderResponseInvalid, ProviderTimeout

logger = logging.getLogger("schemewise.ai.gemini")

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
JSON_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


@runtime_checkable
class GeminiClient(Protocol):
    @property
    def available(self) -> bool: ...

    @property
    def model_name(self) -> str: ...

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> dict[str, Any]: ...


class DisabledGeminiClient:
    """Explicit no-provider implementation used when GEMINI_API_KEY is absent."""

    available = False
    model_name = "disabled"

    def generate_json(self, **_kwargs: Any) -> dict[str, Any]:
        raise ProviderResponseInvalid("Gemini is not configured")


class HttpGeminiClient:
    available = True

    def __init__(self, config: AIConfig, *, client: httpx.Client | None = None) -> None:
        if not config.gemini_configured:
            raise ValueError("GEMINI_API_KEY is required to construct the client")
        self.config = config
        self.model_name = config.gemini_model
        self._client = client or httpx.Client(timeout=config.gemini_timeout_seconds)
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": max(0.0, min(float(temperature), 1.0)),
                "maxOutputTokens": self.config.gemini_max_output_tokens,
                "responseMimeType": "application/json",
            },
            "safetySettings": [
                {
                    "category": "HARM_CATEGORY_HATE_SPEECH",
                    "threshold": "BLOCK_ONLY_HIGH",
                },
                {
                    "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                    "threshold": "BLOCK_ONLY_HIGH",
                },
                {
                    "category": "HARM_CATEGORY_HARASSMENT",
                    "threshold": "BLOCK_ONLY_HIGH",
                },
                {
                    "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                    "threshold": "BLOCK_ONLY_HIGH",
                },
            ],
        }
        url = GEMINI_ENDPOINT.format(model=self.model_name)
        headers = {
            "x-goog-api-key": self.config.gemini_api_key,
            "Content-Type": "application/json",
        }

        for attempt in range(self.config.gemini_max_retries + 1):
            try:
                response = self._client.post(url, headers=headers, json=payload)
            except httpx.TimeoutException as exc:
                if attempt >= self.config.gemini_max_retries:
                    raise ProviderTimeout("Gemini did not respond in time") from exc
                _sleep(attempt)
                continue
            except httpx.HTTPError as exc:
                if attempt >= self.config.gemini_max_retries:
                    raise ProviderResponseInvalid("Gemini could not be reached") from exc
                _sleep(attempt)
                continue

            if response.status_code in RETRYABLE_STATUS:
                if attempt >= self.config.gemini_max_retries:
                    raise ProviderResponseInvalid(
                        f"Gemini returned HTTP {response.status_code} after retries"
                    )
                _sleep(attempt, retry_after=response.headers.get("retry-after"))
                continue
            if response.status_code >= 400:
                logger.warning("Gemini rejected a request with HTTP %s", response.status_code)
                raise ProviderResponseInvalid(
                    f"Gemini rejected the request with HTTP {response.status_code}"
                )

            return _extract_json(response.json())

        raise ProviderResponseInvalid("Gemini did not return a usable response")


def build_gemini_client(config: AIConfig) -> GeminiClient:
    if not config.gemini_configured:
        return DisabledGeminiClient()
    return HttpGeminiClient(config)


def _extract_json(body: Mapping[str, Any]) -> dict[str, Any]:
    candidates = body.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        feedback = body.get("promptFeedback")
        raise ProviderResponseInvalid(
            f"Gemini returned no candidate content ({feedback or 'no feedback'})"
        )
    parts = candidates[0].get("content", {}).get("parts", [])
    if not isinstance(parts, list):
        raise ProviderResponseInvalid("Gemini response has no parts")
    text = "".join(str(part.get("text") or "") for part in parts if isinstance(part, dict))
    text = JSON_FENCE.sub("", text.strip()).strip()
    if not text:
        raise ProviderResponseInvalid("Gemini returned empty content")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
            except json.JSONDecodeError as inner:
                raise ProviderResponseInvalid("Gemini returned invalid JSON") from inner
        else:
            raise ProviderResponseInvalid("Gemini returned invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise ProviderResponseInvalid("Gemini JSON must be an object")
    return parsed


def _sleep(attempt: int, retry_after: str | None = None) -> None:
    delay = min(2.0 * (2**attempt), 8.0)
    if retry_after:
        try:
            delay = min(float(retry_after), 8.0)
        except ValueError:
            pass
    time.sleep(delay)


__all__ = [
    "DisabledGeminiClient",
    "GeminiClient",
    "HttpGeminiClient",
    "build_gemini_client",
]
