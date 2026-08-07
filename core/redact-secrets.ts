/*---------------------------------------------------------------------------------------------
 *  Copyright (c) Microsoft Corporation. All rights reserved.
 *  Licensed under the MIT License. See LICENSE in the project root for license information.
 *--------------------------------------------------------------------------------------------*/

/**
 * Best-effort masking of credential-shaped substrings in transcript text
 * before it is shared with a language model (chat participant / LM tools).
 *
 * Session logs routinely contain secrets users pasted while debugging (API
 * keys, tokens, private keys). Matching targets well-known token prefixes and
 * credential-shaped assignments, so ordinary prose and code remain readable.
 *
 * Threat model: accidental disclosure of secrets a user pasted into a chat.
 * This is NOT an adversarial control -- someone deliberately encoding a secret
 * (base64, split across lines, homoglyphs) will defeat it, and that is out of
 * scope. It is also not a PII scrubber: emails, phone numbers and IP addresses
 * appear constantly in ordinary development transcripts, and redacting them
 * would destroy the analysis this tool exists to perform. The two PII classes
 * handled below (SSN, payment card) are included because they are both
 * high-harm and vanishingly rare in legitimate developer output.
 *
 * NOTE ON WORD BOUNDARIES: `_` is a word character, so `\b` does NOT match
 * between `DB_` and `PASSWORD`. Using `\bpassword` therefore silently misses
 * every `AWS_SECRET_ACCESS_KEY=...` / `DATABASE_PASSWORD=...` style assignment
 * -- the single most common shape a secret takes in a terminal transcript.
 * The assignment patterns below use an explicit `(?<![A-Za-z0-9])` lookbehind
 * instead, which treats `_` and `-` as separators.
 */

/** Left boundary that treats `_` and `-` as separators (unlike `\b`). */
const LB = '(?<![A-Za-z0-9])';

/** Words that mark an identifier as naming a credential. */
const SECRET_WORD =
  '(?:api[_-]?key|access[_-]?key|secret|token|password|passwd|passphrase|credentials?)';

/**
 * A full credential-shaped identifier: the sensitive word plus whatever
 * prefix/suffix the caller wrapped it in (`AWS_SECRET_ACCESS_KEY`,
 * `SECRET_KEY_BASE`, `x-api-key`, `myAuthToken`). Segments are length-bounded
 * so the pattern stays linear-ish on adversarial input.
 */
const SECRET_IDENT = `[A-Za-z0-9_.-]{0,40}${SECRET_WORD}[A-Za-z0-9_.-]{0,40}`;

/**
 * Values that are obviously not secrets. Without this, lowering the minimum
 * value length to catch `password: abc` would also rewrite `token: null`.
 */
const PLACEHOLDER_VALUES = new Set([
  'null', 'nil', 'none', 'true', 'false', 'undefined', 'empty', 'unset', 'n/a', 'na',
  'redacted', 'changeme', 'xxx', 'xxxx', 'todo', 'tbd', 'example', 'test', 'dummy',
  'your_api_key', 'your-api-key', 'yourkeyhere', 'string', 'value', 'secret',
]);

function isPlaceholder(value: string): boolean {
  const v = value.trim().toLowerCase();
  if (v.length === 0) return true;
  if (PLACEHOLDER_VALUES.has(v)) return true;
  // Template markers: <your-key>, ${VAR}, {{ token }}, %s, ***
  if (/^[<${{[]|^%[sd]$|^\*+$|^\.+$|^-+$/.test(v)) return true;
  if (/^(?:x+|0+|1+)$/.test(v)) return true;
  // Pure numbers are metrics, not credentials: "tokens": 1601, port: 8080,
  // input_tokens: 45231. Numeric credential formats (Telegram bot ids, SSNs,
  // cards) are handled by their dedicated patterns above. Deliberate
  // tradeoff: a purely numeric password assignment passes through.
  if (/^\d+(?:\.\d+)?$/.test(v)) return true;
  return false;
}

/* ------------------------------------------------------------------ */
/*  Provider-prefixed tokens (high confidence, effectively zero FP)    */
/*                                                                     */
/*  Minimum lengths are deliberately LOWER than the providers' real    */
/*  token lengths: transcript formatters truncate messages (120- and   */
/*  200-char previews), which can cut a token mid-way. A truncated     */
/*  remnant like `ghp_016C7e2f` is still a partial credential leak,    */
/*  and these prefixes are machine-generated, so loose minimums cost   */
/*  effectively no false positives.                                    */
/* ------------------------------------------------------------------ */

const PRIVATE_KEY_BLOCK = /-----BEGIN [A-Z0-9 ]*PRIVATE KEY( BLOCK)?-----[\s\S]*?(?:-----END [A-Z0-9 ]*PRIVATE KEY( BLOCK)?-----|$)/g;
const GITHUB_TOKEN = /\b(?:gh[pousr]|github_pat)_[A-Za-z0-9_]{8,255}\b/g;
const AWS_ACCESS_KEY_ID = /\b(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{8,16}\b/g;
const SLACK_TOKEN = /\bxox[baprs]-[A-Za-z0-9-]{6,250}\b/g;
const SLACK_APP_TOKEN = /\bxapp-[0-9]-[A-Za-z0-9-]{6,250}\b/g;
const GOOGLE_API_KEY = /\bAIza[0-9A-Za-z_-]{10,35}\b/g;
const GOOGLE_OAUTH_REFRESH = /\b1\/\/0[A-Za-z0-9_-]{20,}/g;
const NPM_TOKEN = /\bnpm_[A-Za-z0-9]{8,36}\b/g;
const GITLAB_PAT = /\bglpat-[A-Za-z0-9_-]{8,80}\b/g;
const SK_API_KEY = /\bsk-[A-Za-z0-9_-]{10,250}\b/g;
// Stripe / underscore-prefixed keys (sk_live_, sk_test_, rk_live_, pk_live_, …).
const STRIPE_KEY = /\b[srp]k_(?:live|test)_[0-9A-Za-z]{6,255}\b/g;
const STRIPE_WEBHOOK_SECRET = /\bwhsec_[A-Za-z0-9]{8,}\b/g;
const HUGGINGFACE_TOKEN = /\bhf_[A-Za-z0-9]{10,40}\b/g;
const TWILIO_SID = /\b(?:AC|SK)[0-9a-f]{32}\b/g;
const SENDGRID_KEY = /\bSG\.[A-Za-z0-9_-]{16,32}\.[A-Za-z0-9_-]{16,64}\b/g;
const TELEGRAM_BOT_TOKEN = /\b\d{8,12}:AA[A-Za-z0-9_-]{30,40}\b/g;
const DISCORD_BOT_TOKEN = /\b[MNO][A-Za-z0-9_-]{22,27}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,40}\b/g;
const DATABRICKS_TOKEN = /\bdapi[0-9a-f]{32}\b/g;
const SHOPIFY_TOKEN = /\bshp(?:at|ca|pa|ss)_[0-9a-fA-F]{32,64}\b/g;
const SQUARE_TOKEN = /\b(?:sq0atp|sq0csp)-[A-Za-z0-9_-]{20,60}\b/g;
const DOPPLER_TOKEN = /\bdp\.(?:st|pt|ct|sa|scim)\.(?:[a-z0-9_-]{1,20}\.)?[A-Za-z0-9_-]{20,50}\b/g;
const AZURE_CLIENT_SECRET = /\b[A-Za-z0-9_~.-]{3}\d[A-Za-z]~[A-Za-z0-9_~.-]{31,40}\b/g;
const JWT = /\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b/g;
const AUTH_HEADER = /\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{16,512}/gi;

/** Credentials embedded in a connection-string URI (scheme://user:pass@host). */
const CONNECTION_STRING_CREDS = /\b([a-z][a-z0-9+.-]*:\/\/)[^\s:@/]+:[^\s@/]+@/gi;

/* ------------------------------------------------------------------ */
/*  Credential-shaped assignments                                      */
/* ------------------------------------------------------------------ */

/** Quoted assignment whose value may contain spaces: "password": "two words". */
const QUOTED_SECRET_ASSIGNMENT = new RegExp(
  `${LB}(${SECRET_IDENT})(["']?\\s*[:=]\\s*)(["'])((?:(?!\\3).){3,512})\\3`,
  'gi',
);

/** Bare assignment: DB_PASSWORD=hunter2, api-key: abc123, ?token=abc123.
 *  Closing brackets terminate the value ("output_tokens": 892} in JSON);
 *  machine-generated credentials never contain them. */
const KEY_VALUE_ASSIGNMENT = new RegExp(
  `${LB}(${SECRET_IDENT})(["']?\\s*[:=]\\s*)(["']?)([^\\s"'\`;,&)}\\]]{3,512})\\3`,
  'gi',
);

/* ------------------------------------------------------------------ */
/*  High-harm PII                                                      */
/* ------------------------------------------------------------------ */

/** US SSN, excluding the ranges the SSA never issues (cuts most false hits). */
const US_SSN = /\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b/g;

/** Payment-card candidate; confirmed by Luhn before redacting. */
const CARD_CANDIDATE = /\b\d[\d -]{11,21}\d\b/g;

function passesLuhn(digits: string): boolean {
  let sum = 0;
  let double = false;
  for (let i = digits.length - 1; i >= 0; i--) {
    let d = digits.charCodeAt(i) - 48;
    if (double) {
      d *= 2;
      if (d > 9) d -= 9;
    }
    sum += d;
    double = !double;
  }
  return sum % 10 === 0;
}

/* ------------------------------------------------------------------ */

/** Mask credential-shaped substrings, keeping surrounding text intact. */
export function redactSecrets(text: string): string {
  if (!text) return text;
  return text
    .replaceAll(PRIVATE_KEY_BLOCK, '[REDACTED:private-key]')
    .replaceAll(GITHUB_TOKEN, '[REDACTED:github-token]')
    .replaceAll(AWS_ACCESS_KEY_ID, '[REDACTED:aws-key-id]')
    .replaceAll(SLACK_TOKEN, '[REDACTED:slack-token]')
    .replaceAll(SLACK_APP_TOKEN, '[REDACTED:slack-token]')
    .replaceAll(GOOGLE_API_KEY, '[REDACTED:google-api-key]')
    .replaceAll(GOOGLE_OAUTH_REFRESH, '[REDACTED:google-oauth-token]')
    .replaceAll(NPM_TOKEN, '[REDACTED:npm-token]')
    .replaceAll(GITLAB_PAT, '[REDACTED:gitlab-token]')
    .replaceAll(STRIPE_KEY, '[REDACTED:stripe-key]')
    .replaceAll(STRIPE_WEBHOOK_SECRET, '[REDACTED:stripe-webhook-secret]')
    .replaceAll(SK_API_KEY, '[REDACTED:api-key]')
    .replaceAll(HUGGINGFACE_TOKEN, '[REDACTED:huggingface-token]')
    .replaceAll(TWILIO_SID, '[REDACTED:twilio-sid]')
    .replaceAll(SENDGRID_KEY, '[REDACTED:sendgrid-key]')
    .replaceAll(TELEGRAM_BOT_TOKEN, '[REDACTED:telegram-token]')
    .replaceAll(DISCORD_BOT_TOKEN, '[REDACTED:discord-token]')
    .replaceAll(DATABRICKS_TOKEN, '[REDACTED:databricks-token]')
    .replaceAll(SHOPIFY_TOKEN, '[REDACTED:shopify-token]')
    .replaceAll(SQUARE_TOKEN, '[REDACTED:square-token]')
    .replaceAll(DOPPLER_TOKEN, '[REDACTED:doppler-token]')
    .replaceAll(AZURE_CLIENT_SECRET, '[REDACTED:azure-client-secret]')
    .replaceAll(JWT, '[REDACTED:jwt]')
    .replaceAll(CONNECTION_STRING_CREDS, '$1[REDACTED]@')
    .replaceAll(AUTH_HEADER, '$1 [REDACTED]')
    .replaceAll(QUOTED_SECRET_ASSIGNMENT, (m, ident, sep, quote, value) =>
      isPlaceholder(value) ? m : `${ident}${sep}${quote}[REDACTED]${quote}`)
    .replaceAll(KEY_VALUE_ASSIGNMENT, (m, ident, sep, quote, value) =>
      isPlaceholder(value) ? m : `${ident}${sep}${quote}[REDACTED]${quote}`)
    .replaceAll(US_SSN, '[REDACTED:ssn]')
    .replaceAll(CARD_CANDIDATE, (m: string) => {
      const digits = m.replace(/\D/g, '');
      if (digits.length < 13 || digits.length > 19) return m;
      return passesLuhn(digits) ? '[REDACTED:card-number]' : m;
    });
}
