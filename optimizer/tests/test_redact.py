"""Redaction of retrieved context.

Fixtures are assembled at runtime from split halves. GitHub push protection
scans the raw bytes of every commit and blocks provider-shaped tokens even
when synthetic, since formats without a checksum cannot be proven fake. The
join happens before `redact()` sees the string, so the corpus is identical
either way — the same idiom `test/redact-secrets.test.ts` uses.
"""

from __future__ import annotations

import pytest

from coach_gepa.redact import PLACEHOLDER, contains_secret, redact


def t(*parts: str) -> str:
    return "".join(parts)


SECRETS = [
    ("github PAT", t("token ghp_", "016C7e2f3A4b5C6d7E8f9A0b1C2d3E4f5A6b7C")),
    ("aws access key id", t("AKIA", "IOSFODNN7EXAMPLE")),
    ("slack bot token", t("xoxb-", "123456789012-1234567890123-AbCdEfGhIjKlMnOp")),
    ("google api key", t("AIza", "SyDaGmWKa4JsXZ-HjGw7ISLn_3namBGewQe")),
    ("npm token", t("npm_", "abcdefghijklmnopqrstuvwxyz0123456789")),
    ("gitlab pat", t("glpat-", "ABCDEFGHIJKLMNOPQRST")),
    ("openai key", t("sk-", "abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGH")),
    ("anthropic key", t("sk-ant-", "api03-AbCdEf0123456789_GhIjKlMnOpQrStUvWxYz")),
    ("stripe live key", t("sk_live_", "4eC39HqLyjWDarjtT1zdp7dc")),
    ("huggingface token", t("hf_", "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghij")),
    ("jwt", t("eyJhbGciOiJIUzI1NiJ9.", "eyJzdWIiOiIxMjM0NTY3ODkwIn0.", "dozjgNryP4J3jVmNHl0w5N")),
    ("rsa private key", "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n-----END RSA PRIVATE KEY-----"),
    ("postgres url", "postgres://admin:s3cr3tP4ss@db.example.com:5432/app"),
]

ASSIGNMENTS = [
    ("aws secret", "AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"),
    ("database password", "DATABASE_PASSWORD=hunter2hunter2hunter2"),
    ("lowercase snake", "db_password=hunter2hunter2"),
    ("quoted export", 'export DB_PASSWORD="p@ssw0rd-longenough-123"'),
    ("json field", '{"api_key": "abcdef1234567890abcdef"}'),
    ("url query param", "https://api.example.com/v1?token=abcdef1234567890abcdef"),
    ("bearer header", "Authorization: Bearer abcdef1234567890ABCDEF"),
]

BENIGN = [
    ("prose", "We should rotate the token policy next sprint."),
    ("token count", "The session used 45231 tokens across 12 requests."),
    ("shell interpolation", "api_key: ${OPENAI_API_KEY}"),
    ("angle placeholder", "api_key: <your-api-key>"),
    ("null placeholder", "token: null"),
    ("already redacted", "api_key: [REDACTED]"),
    ("code reference", "see core/redact-secrets.ts:42 for the pattern"),
    ("import line", "import { redactSecrets } from '../core/redact-secrets';"),
]


@pytest.mark.parametrize("name,value", SECRETS, ids=[n for n, _ in SECRETS])
def test_provider_credentials_are_masked(name: str, value: str):
    assert PLACEHOLDER in redact(value), name


@pytest.mark.parametrize("name,value", ASSIGNMENTS, ids=[n for n, _ in ASSIGNMENTS])
def test_credential_assignments_are_masked(name: str, value: str):
    assert PLACEHOLDER in redact(value), name


@pytest.mark.parametrize("name,value", BENIGN, ids=[n for n, _ in BENIGN])
def test_ordinary_code_survives(name: str, value: str):
    assert redact(value) == value, name


def test_underscore_boundary_regression():
    """`\\b` cannot match between `_` and a letter, so a `\\b`-anchored pattern
    misses every SCREAMING_SNAKE assignment. Same defect as the TS redactor."""
    out = redact("AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")
    assert "wJalrXUtnFEMI" not in out
    assert "AWS_SECRET_ACCESS_KEY" in out, "the identifier must stay readable"


def test_redaction_is_idempotent():
    corpus = "\n".join(value for _, value in SECRETS + ASSIGNMENTS)
    once = redact(corpus)
    assert redact(once) == once


def test_no_fragment_of_a_masked_secret_survives():
    secret = t("ghp_", "016C7e2f3A4b5C6d7E8f9A0b1C2d3E4f5A6b7C")
    assert "016C7e2f" not in redact(f"here it is: {secret} ok")


def test_empty_input():
    assert redact("") == ""


def test_contains_secret_predicate():
    assert contains_secret(t("sk_live_", "4eC39HqLyjWDarjtT1zdp7dc")) is True
    assert contains_secret("just some prose about tokens") is False


def test_does_not_backtrack_catastrophically():
    import time

    probes = [
        "lorem ipsum dolor sit amet " * 20_000,
        "MY_SECRET_TOKEN_KEY=" * 10_000,
        "password: \"" + "x" * 50_000,
        "-----BEGIN PRIVATE KEY-----\n" + "A" * 200_000,
    ]
    for probe in probes:
        started = time.monotonic()
        redact(probe)
        assert time.monotonic() - started < 2.0
