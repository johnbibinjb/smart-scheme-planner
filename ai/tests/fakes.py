"""Network-free provider doubles used only by the AI unit tests."""

from __future__ import annotations

from typing import Any


class FakeGeminiClient:
    """A configured-looking Gemini client that never reaches the network."""

    available = True

    def __init__(
        self,
        payload: dict[str, Any] | Exception,
        *,
        model_name: str = "fake-gemini",
    ) -> None:
        self.payload = payload
        self.model_name = model_name
        self.calls: list[dict[str, Any]] = []

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "temperature": temperature,
            }
        )
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class StubHttpClient:
    """Minimal ``httpx.Client`` double that returns queued responses or raises."""

    def __init__(self, *results: Any) -> None:
        self.results = list(results)
        self.calls: list[dict[str, Any]] = []

    def post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, Any],
    ) -> Any:
        self.calls.append({"url": url, "headers": headers, "json": json})
        if not self.results:
            raise AssertionError("StubHttpClient received more requests than expected")
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result
