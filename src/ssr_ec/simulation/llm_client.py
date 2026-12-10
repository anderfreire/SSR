"""OpenAI-compatible LLM client supporting Groq, Gemini, and OpenAI with token tracking."""

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class LLMResponse:
    """Raw text completion with exact token usage and latency telemetry."""

    text: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float


class ChatBackend(Protocol):
    """Protocol allowing real HTTP backends and deterministic mock backends in tests."""

    def complete(self, system_prompt: str, user_prompt: str) -> LLMResponse: ...


def estimate_prompt_tokens(system_prompt: str, user_prompt: str) -> int:
    """Rough conservative token estimate (~3.5 chars/token for Spanish) for dry-runs."""
    return max(1, (len(system_prompt) + len(user_prompt)) // 3)


class OpenAICompatibleClient:
    """Lightweight stdlib HTTP client for Groq, Gemini, and OpenAI chat completions."""

    def __init__(
        self,
        endpoint_url: str,
        api_key: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 180,
        min_delay_seconds: float = 0.5,
        timeout_seconds: int = 30,
    ) -> None:
        self.endpoint_url = endpoint_url
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.min_delay_seconds = min_delay_seconds
        self.timeout_seconds = timeout_seconds
        self._last_call_ts = 0.0

    def complete(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        elapsed_since_last = time.monotonic() - self._last_call_ts
        if elapsed_since_last < self.min_delay_seconds:
            time.sleep(self.min_delay_seconds - elapsed_since_last)

        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint_url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "ssr-ec/0.1.0",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        t0 = time.monotonic()
        raw: dict[str, Any] = {}
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", "ignore")
                if exc.code in {429, 500, 502, 503} and attempt < 4:
                    time.sleep(6.0 * (attempt + 1))
                    continue
                raise RuntimeError(f"LLM API error {exc.code}: {err_body[:300]}") from exc
            finally:
                self._last_call_ts = time.monotonic()

        latency_ms = (self._last_call_ts - t0) * 1000.0
        text = str(raw["choices"][0]["message"].get("content") or "").strip()
        if not text:
            finish = raw["choices"][0].get("finish_reason")
            raise RuntimeError(f"LLM returned empty content (finish_reason={finish})")
        usage = raw.get("usage") or {}
        p_tok = int(
            usage.get("prompt_tokens") or estimate_prompt_tokens(system_prompt, user_prompt)
        )
        c_tok = int(usage.get("completion_tokens") or max(1, len(text) // 4))
        t_tok = int(usage.get("total_tokens") or (p_tok + c_tok))

        return LLMResponse(
            text=text,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=t_tok,
            latency_ms=round(latency_ms, 1),
        )
