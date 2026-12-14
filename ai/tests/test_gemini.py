"""Gemini HTTP adapter: bounded retries, timeouts and strict JSON parsing."""

from __future__ import annotations

import httpx
import pytest

from ai.config import AIConfig
from ai.errors import ProviderResponseInvalid, ProviderTimeout
from ai.llm.gemini import (
    DisabledGeminiClient,
    HttpGeminiClient,
    build_gemini_client,
)
from ai.tests.fakes import StubHttpClient


def _config(**overrides) -> AIConfig:
    values = {
        "gemini_api_key": "synthetic-test-key",
        "gemini_model": "gemini-test",
        "gemini_timeout_seconds": 1.0,
        "gemini_max_retries": 1,
        "gemini_max_output_tokens": 256,
    }
    values.update(overrides)
    return AIConfig(**values)


def _response(text: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "candidates": [
                {"content": {"parts": [{"text": text}]}}
            ]
        },
    )


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ai.llm.gemini._sleep", lambda *_args, **_kwargs: None)


def test_request_payload_and_headers_are_explicit() -> None:
    stub = StubHttpClient(_response('{"facts": []}'))
    client = HttpGeminiClient(_config(), client=stub)

    result = client.generate_json(system_prompt="Synthetic system", user_prompt="Synthetic user")

    assert result == {"facts": []}
    call = stub.calls[0]
    assert call["url"].endswith("models/gemini-test:generateContent")
    assert call["headers"]["x-goog-api-key"] == "synthetic-test-key"
    assert call["json"]["system_instruction"]["parts"][0]["text"] == "Synthetic system"
    assert call["json"]["generationConfig"]["responseMimeType"] == "application/json"
    assert call["json"]["generationConfig"]["temperature"] == 0.1


def test_json_fences_and_surrounding_text_are_tolerated() -> None:
    fenced = StubHttpClient(_response('```json\n{"facts": []}\n```'))
    prose = StubHttpClient(_response('Result follows: {"ok": true} end'))

    assert HttpGeminiClient(_config(), client=fenced).generate_json(
        system_prompt="s", user_prompt="u"
    ) == {"facts": []}
    assert HttpGeminiClient(_config(), client=prose).generate_json(
        system_prompt="s", user_prompt="u"
    ) == {"ok": True}


def test_invalid_json_is_rejected() -> None:
    stub = StubHttpClient(_response("not json at all"))

    with pytest.raises(ProviderResponseInvalid, match="invalid JSON"):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )


def test_non_object_json_is_rejected() -> None:
    stub = StubHttpClient(_response("[1, 2, 3]"))

    with pytest.raises(ProviderResponseInvalid, match="must be an object"):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )


def test_empty_content_is_rejected() -> None:
    stub = StubHttpClient(_response("   "))

    with pytest.raises(ProviderResponseInvalid, match="empty content"):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )


def test_missing_candidates_is_rejected_with_safe_feedback() -> None:
    stub = StubHttpClient(
        httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}})
    )

    with pytest.raises(ProviderResponseInvalid, match="no candidate content"):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )


def test_retryable_status_is_retried_then_succeeds() -> None:
    stub = StubHttpClient(
        httpx.Response(429, headers={"retry-after": "0"}),
        _response('{"ok": true}'),
    )
    client = HttpGeminiClient(_config(), client=stub)

    assert client.generate_json(system_prompt="s", user_prompt="u") == {"ok": True}
    assert len(stub.calls) == 2


def test_exhausted_retries_are_reported_without_leaking_the_body() -> None:
    stub = StubHttpClient(
        httpx.Response(503),
        httpx.Response(503),
    )

    with pytest.raises(ProviderResponseInvalid, match="HTTP 503 after retries"):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )
    assert len(stub.calls) == 2


def test_timeout_is_retried_then_raised() -> None:
    stub = StubHttpClient(httpx.ReadTimeout("synthetic timeout"), httpx.ReadTimeout("again"))

    with pytest.raises(ProviderTimeout):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )
    assert len(stub.calls) == 2


def test_network_error_is_reported_after_retries() -> None:
    stub = StubHttpClient(httpx.ConnectError("synthetic network failure"), httpx.ConnectError("again"))

    with pytest.raises(ProviderResponseInvalid, match="could not be reached"):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )


def test_non_retryable_status_is_not_retried() -> None:
    stub = StubHttpClient(httpx.Response(400, json={"error": {"message": "bad request"}}))

    with pytest.raises(ProviderResponseInvalid, match="HTTP 400"):
        HttpGeminiClient(_config(), client=stub).generate_json(
            system_prompt="s", user_prompt="u"
        )
    assert len(stub.calls) == 1


def test_client_requires_an_api_key() -> None:
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        HttpGeminiClient(AIConfig())


def test_builder_returns_an_explicit_disabled_client_without_a_key() -> None:
    client = build_gemini_client(AIConfig())

    assert isinstance(client, DisabledGeminiClient)
    assert client.available is False
    with pytest.raises(ProviderResponseInvalid, match="not configured"):
        client.generate_json(system_prompt="s", user_prompt="u")


def test_builder_returns_the_http_client_when_configured() -> None:
    client = build_gemini_client(_config())
    try:
        assert isinstance(client, HttpGeminiClient)
        assert client.available is True
    finally:
        client.close()  # type: ignore[attr-defined]
