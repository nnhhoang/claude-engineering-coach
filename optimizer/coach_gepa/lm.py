"""Model callables.

GEPA accepts any `callable(prompt) -> str`, so no SDK is required. This module
implements the Anthropic Messages API over `urllib` from the standard library,
which keeps the optimizer's dependency set at exactly one package (`gepa`,
which itself has no required runtime dependencies). Fewer dependencies is a
security property here, not an aesthetic one: this tool holds an API key and
sends it source code.

`OfflineLM` is the default. Running the optimizer without explicitly choosing
a live model does not silently start spending money — it fails with an
instruction.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


class LMError(RuntimeError):
    pass


def _as_text(prompt: Any) -> str:
    if isinstance(prompt, str):
        return prompt
    if isinstance(prompt, list):
        parts = []
        for message in prompt:
            if isinstance(message, dict):
                parts.append(str(message.get("content", "")))
            else:  # pragma: no cover - defensive
                parts.append(str(message))
        return "\n\n".join(parts)
    return str(prompt)  # pragma: no cover - defensive


class OfflineLM:
    """Refuses every call. The default, so a live run must be chosen on purpose."""

    name = "offline"

    def __call__(self, prompt: Any) -> str:
        raise LMError(
            "no model configured: this run would call a live LM. Pass --task-model / "
            "--reflection-model explicitly, or use --dry-run to exercise the pipeline "
            "without spending anything."
        )


class AnthropicLM:
    """Minimal Anthropic Messages client with bounded retries."""

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        max_tokens: int = 2048,
        temperature: float = 0.0,
        timeout_s: int = 120,
        max_retries: int = 3,
    ) -> None:
        self.model = model
        self.name = model
        self.max_tokens = max_tokens
        # Temperature 0 by default: prompt optimization compares candidates, and
        # sampling noise would be attributed to the prompt.
        self.temperature = temperature
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        if not self._api_key:
            raise LMError(
                "ANTHROPIC_API_KEY is not set; export it or pass --api-key-env with the "
                "name of the variable that holds it"
            )

    def __call__(self, prompt: Any) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
                "messages": [{"role": "user", "content": _as_text(prompt)}],
            }
        ).encode("utf-8")

        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            request = urllib.request.Request(
                ANTHROPIC_URL,
                data=payload,
                headers={
                    "content-type": "application/json",
                    "x-api-key": self._api_key,
                    "anthropic-version": ANTHROPIC_VERSION,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                    body = json.loads(response.read().decode("utf-8"))
                blocks = body.get("content", [])
                return "".join(
                    block.get("text", "") for block in blocks if block.get("type") == "text"
                )
            except urllib.error.HTTPError as exc:
                # 4xx other than rate limiting will not fix themselves.
                if exc.code not in (408, 429, 500, 502, 503, 529):
                    detail = exc.read().decode("utf-8", "replace")[:400]
                    raise LMError(f"Anthropic API error {exc.code}: {detail}") from exc
                last_error = exc
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_error = exc
            time.sleep(min(2**attempt, 8))
        raise LMError(f"Anthropic request failed after {self.max_retries} attempts: {last_error}")


def build_lm(spec: str) -> Any:
    """Resolve a `--task-model` / `--reflection-model` value to a callable."""
    if spec in ("", "offline"):
        return OfflineLM()
    if spec.startswith("anthropic/"):
        return AnthropicLM(spec.split("/", 1)[1])
    if spec.startswith("claude-"):
        return AnthropicLM(spec)
    # Anything else is handed to GEPA's own LiteLLM-backed `LM`, which is an
    # optional dependency — import it lazily so its absence is only an error
    # for people who asked for it.
    try:
        from gepa.lm import LM
    except ImportError as exc:  # pragma: no cover - depends on env
        raise LMError(f"cannot build a model for {spec!r}: {exc}") from exc
    return LM(spec)
