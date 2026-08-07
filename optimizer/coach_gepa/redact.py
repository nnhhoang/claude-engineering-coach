"""Secret redaction for retrieved codebase context.

Codebase retrieval is untargeted by nature: a query for "auth" happily returns
`.env.local`. Every byte of retrieved context is sent to a third-party LM, so
redaction runs at that boundary — before the context reaches a prompt, not
after.

This mirrors `core/redact-secrets.ts` (the TypeScript redactor on the MCP
side); it is deliberately a small independent implementation rather than a
shell-out, because a subprocess hop is one more failure mode on a path that
must never fail open. The two are pinned to the same corpus shape by
`tests/test_redact.py`.

Fail-closed rule: when a pattern is uncertain, redact. Over-redaction costs
the optimizer a little context quality; under-redaction leaks a credential to
a model provider.
"""

from __future__ import annotations

import re

PLACEHOLDER = "[REDACTED]"

# Values that look credential-shaped but carry no secret. Redacting them would
# destroy signal for no benefit.
_PLACEHOLDER_VALUES = frozenset(
    {
        "null",
        "none",
        "true",
        "false",
        "changeme",
        "redacted",
        "example",
        "your-api-key",
        "xxx",
    }
)

# Provider-prefixed credentials. Minimum lengths sit BELOW real token lengths
# on purpose: retrieval snippets are truncated at line boundaries, so a token
# may arrive already cut in half and must still be masked.
_PROVIDER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bghp_[A-Za-z0-9]{8,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{12,}"),
    re.compile(r"\bAKIA[0-9A-Z]{8,}"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{8,}"),
    re.compile(r"\bxapp-[0-9]-[A-Za-z0-9-]{8,}"),
    re.compile(r"\bAIza[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\bnpm_[A-Za-z0-9]{8,}"),
    re.compile(r"\bglpat-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{10,}"),
    re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9]{8,}"),
    re.compile(r"\bwhsec_[A-Za-z0-9]{8,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{8,}"),
    re.compile(r"\bshpat_[A-Za-z0-9]{8,}"),
    re.compile(r"\bdapi[0-9a-f]{8,}"),
    re.compile(r"\bsq0atp-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\bSG\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"),
    re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:@/]+:[^\s@]+@\S+"),
)

# `_` is a word character, so `\b` does NOT match between `DB_` and `PASSWORD`.
# An explicit non-alphanumeric lookbehind is required or every SCREAMING_SNAKE
# assignment — the most common shape a credential takes in a config file —
# escapes redaction. Same defect the TS redactor was patched for; see VENDOR.md.
_CREDENTIAL_KEY = r"(?<![A-Za-z0-9])((?:[A-Za-z0-9_.\-]*)(?:secret|password|passwd|token|api[_.\-]?key|access[_.\-]?key|private[_.\-]?key|credential|auth)(?:[A-Za-z0-9_.\-]*))"

_ASSIGNMENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    # KEY=value / KEY: value / "key": "value", each optionally quoted.
    # The quote AFTER the key is what makes the JSON form work: without it,
    # `{"api_key": "..."}` fails to match the separator and leaks.
    re.compile(_CREDENTIAL_KEY + r"([\"']?\s*[:=]\s*)([\"']?)([^\s\"',;]{4,})\3", re.IGNORECASE),
    # ?token=value in URLs
    re.compile(r"([?&](?:token|key|api[_-]?key|secret|password)=)([^&\s]{4,})", re.IGNORECASE),
)

_AUTH_HEADER = re.compile(r"(Authorization\s*:\s*(?:Bearer|Basic|Token)\s+)(\S{6,})", re.IGNORECASE)


def _is_placeholder(value: str) -> bool:
    stripped = value.strip().strip("\"'")
    if not stripped:
        return True
    low = stripped.lower()
    if low in _PLACEHOLDER_VALUES:
        return True
    if stripped.startswith(("${", "<", "{{", "$(")):
        return True
    if stripped.startswith("[REDACTED"):
        return True
    # A run of a single masking character (xxxxxxx, *******).
    return len(set(stripped)) == 1 and stripped[0] in "x*.-•"


def redact(text: str) -> str:
    """Mask credentials in `text`. Idempotent, and safe on empty input."""
    if not text:
        return text

    out = text
    for pattern in _PROVIDER_PATTERNS:
        out = pattern.sub(PLACEHOLDER, out)

    def _assignment_sub(match: re.Match[str]) -> str:
        groups = match.groups()
        value = groups[-1]
        if _is_placeholder(value):
            return match.group(0)
        # Rebuild from the leading groups so the identifier stays readable —
        # "DATABASE_PASSWORD=[REDACTED]" is far better diagnostics than a
        # wholly masked line.
        if len(groups) == 4:
            key, separator, quote, _ = groups
            # Re-emit the closing quote the backreference consumed, so a
            # redacted config file stays parseable.
            return f"{key}{separator}{quote}{PLACEHOLDER}{quote}"
        return "".join(g or "" for g in groups[:-1]) + PLACEHOLDER

    for pattern in _ASSIGNMENT_PATTERNS:
        out = pattern.sub(_assignment_sub, out)

    out = _AUTH_HEADER.sub(lambda m: f"{m.group(1)}{PLACEHOLDER}", out)
    return out


def contains_secret(text: str) -> bool:
    """True when redaction would change `text` — used as an output-side assertion."""
    return redact(text) != text
