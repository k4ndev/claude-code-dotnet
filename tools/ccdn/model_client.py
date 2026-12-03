"""Minimal, dependency-free Anthropic Messages API client for paid, opt-in model evaluations.

Safety properties: finite timeout, bounded retries only for transient failures, a hard request budget,
no secret in any error or log text, and model output treated as untrusted data (never executed).
"""

from __future__ import annotations

import json
import random
import socket
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

API_VERSION = "2023-06-01"
DEFAULT_BASE_URL = "https://api.anthropic.com"
RETRYABLE_STATUS = frozenset({408, 429, 500, 502, 503, 504, 529})
MAX_ERROR_TEXT = 300

# transport(url, headers, body, timeout) -> (status, headers, body); raises OSError/TimeoutError on network failure.
Transport = Callable[[str, dict[str, str], bytes, float], tuple[int, dict[str, str], bytes]]


class ModelError(Exception):
    """A request failed permanently or after the retry budget; the message never contains the API key."""

    def __init__(self, message: str, *, status: int | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.status = status
        self.retryable = retryable


class BudgetExceeded(ModelError):
    pass


@dataclass(frozen=True)
class ModelResponse:
    text: str
    model: str
    stop_reason: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_seconds: float
    attempts: int


def urllib_transport(url: str, headers: dict[str, str], body: bytes, timeout: float) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https base URL or explicit test URL
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in (error.headers or {}).items()}, error.read() or b""


def redact(text: str, secrets: list[str]) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    return text


class AnthropicClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 60.0,
        max_retries: int = 2,
        max_requests: int = 10,
        max_backoff: float = 30.0,
        transport: Transport = urllib_transport,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        rng: random.Random | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("an API key is required")
        if not model:
            raise ValueError("a model identifier is required")
        if timeout <= 0 or max_retries < 0 or max_requests < 1:
            raise ValueError("timeout must be positive, max_retries >= 0 and max_requests >= 1")
        self._api_key = api_key
        self.model = model
        self._url = base_url.rstrip("/") + "/v1/messages"
        self.timeout = timeout
        self.max_retries = max_retries
        self.max_requests = max_requests
        self.max_backoff = max_backoff
        self._transport = transport
        self._sleep = sleep
        self._clock = clock
        self._rng = rng or random.Random(0)
        self.requests_sent = 0

    def _error(self, message: str, **kwargs: object) -> ModelError:
        return ModelError(redact(message, [self._api_key])[:MAX_ERROR_TEXT], **kwargs)  # type: ignore[arg-type]

    def _delay(self, attempt: int, headers: dict[str, str]) -> float:
        retry_after = headers.get("retry-after")
        if retry_after is not None:
            try:
                return min(max(float(retry_after), 0.0), self.max_backoff)
            except ValueError:
                pass
        return min(self.max_backoff, (2 ** attempt) * 0.5 + self._rng.uniform(0, 0.5))

    def complete(self, *, system: str, user: str, max_tokens: int, temperature: float = 0.0) -> ModelResponse:
        body = json.dumps({
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }).encode("utf-8")
        headers = {"x-api-key": self._api_key, "anthropic-version": API_VERSION, "content-type": "application/json"}
        started = self._clock()
        attempt = 0
        while True:
            if self.requests_sent >= self.max_requests:
                raise BudgetExceeded(f"request budget of {self.max_requests} exhausted; no further paid calls were made")
            self.requests_sent += 1
            attempt += 1
            try:
                status, response_headers, payload = self._transport(self._url, headers, body, self.timeout)
            except (TimeoutError, socket.timeout, OSError) as error:
                failure = self._error(f"network error: {type(error).__name__}: {error}", retryable=True)
                response_headers = {}
            else:
                if 200 <= status < 300:
                    return self._parse(payload, started, attempt)
                failure = self._error(
                    f"HTTP {status}: {self._describe(payload)}", status=status, retryable=status in RETRYABLE_STATUS,
                )
            if not failure.retryable or attempt > self.max_retries:
                raise failure
            self._sleep(self._delay(attempt, response_headers))

    @staticmethod
    def _describe(payload: bytes) -> str:
        try:
            data = json.loads(payload.decode("utf-8", errors="replace"))
            error = data.get("error", {}) if isinstance(data, dict) else {}
            return f"{error.get('type', 'error')}: {error.get('message', '')}"
        except (ValueError, AttributeError):
            return "non-JSON error body"

    def _parse(self, payload: bytes, started: float, attempts: int) -> ModelResponse:
        try:
            data = json.loads(payload.decode("utf-8"))
            blocks = data["content"]
            text = "".join(block.get("text", "") for block in blocks if isinstance(block, dict) and block.get("type") == "text")
            usage = data.get("usage") or {}
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise self._error(f"malformed API response: {type(error).__name__}") from error
        return ModelResponse(
            text=text,
            model=str(data.get("model", self.model)),
            stop_reason=data.get("stop_reason"),
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            latency_seconds=round(self._clock() - started, 3),
            attempts=attempts,
        )
