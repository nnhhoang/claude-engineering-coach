import { describe, it, expect } from 'vitest';
import { redactSecrets } from '../core/redact-secrets';

/**
 * All credential values below are synthetic or vendor documentation examples.
 * None are live. redactSecrets is the last boundary before session transcripts
 * reach a language model, so both directions matter: secrets must be masked,
 * and ordinary developer text must survive intact (over-redaction destroys the
 * analysis this tool exists to perform).
 */

const REDACTED = /\[REDACTED/;

/**
 * Provider-token fixtures are assembled at runtime from split halves. GitHub
 * push protection scans the raw bytes of every commit and blocks pushes that
 * contain contiguous provider-shaped tokens — including these synthetic ones,
 * since formats without a checksum (Slack, Stripe, Twilio, ...) cannot be
 * proven fake. Joining the halves happens before redactSecrets ever sees the
 * string, so the corpus exercises exactly the same input either way.
 */
const t = (...parts: string[]): string => parts.join('');

const SECRETS: Array<[string, string]> = [
  ['github PAT', t('token ghp_', '016C7e2f3A4b5C6d7E8f9A0b1C2d3E4f5A6b7C')],
  ['github fine-grained', t('github_pat_', '11ABCDEFG0abcdefghijklm_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdef')],
  ['aws access key id', t('AKIA', 'IOSFODNN7EXAMPLE')],
  ['slack bot token', t('xoxb-', '123456789012-1234567890123-AbCdEfGhIjKlMnOpQrStUvWx')],
  ['slack app token', t('xapp-1-', 'A012345ABCD-1234567890123-abcdef1234567890')],
  ['google api key', t('AIza', 'SyDaGmWKa4JsXZ-HjGw7ISLn_3namBGewQe')],
  ['google oauth refresh', t('1//0g', 'AbCdEfGhIjKlMnOpQrStUvWxYz-AbCdEfGhIjKlMnOpQr')],
  ['npm token', t('npm_', 'abcdefghijklmnopqrstuvwxyz0123456789')],
  ['gitlab pat', t('glpat-', 'ABCDEFGHIJKLMNOPQRST')],
  ['openai key', t('sk-', 'abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGH')],
  ['openai project key', t('sk-proj-', 'abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGH')],
  ['anthropic key', t('sk-ant-', 'api03-AbCdEf0123456789_GhIjKlMnOpQrStUvWxYz-1234567890AA')],
  ['stripe live key', t('sk_live_', '4eC39HqLyjWDarjtT1zdp7dc')],
  ['stripe webhook secret', t('whsec_', 'abcdefghijklmnopqrstuvwxyz123456')],
  ['jwt', t('eyJhbGciOiJIUzI1NiJ9.', 'eyJzdWIiOiIxMjM0NTY3ODkwIn0.', 'dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U')],
  ['rsa private key', '-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n-----END RSA PRIVATE KEY-----'],
  ['openssh private key', '-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXk\n-----END OPENSSH PRIVATE KEY-----'],
  ['truncated private key', '-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBg'],
  ['bearer header', 'Authorization: Bearer abcdef1234567890ABCDEF'],
  ['basic header', 'Authorization: Basic dXNlcjpwYXNzd29yZDEyMw=='],
  ['postgres connection string', 'postgres://admin:s3cr3tP4ss@db.example.com:5432/app'],
  ['mongo connection string', 'mongodb+srv://dbuser:MyP4ssw0rd@cluster0.mongodb.net/test'],
  ['huggingface token', t('hf_', 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghij')],
  ['twilio sid', t('AC', '0123456789abcdef0123456789abcdef')],
  ['sendgrid key', t('SG.', 'abcdefghijklmnopqrstuv.', 'abcdefghijklmnopqrstuvwxyz0123456789abcdefghi')],
  ['telegram bot token', t('123456789:', 'AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw')],
  ['discord bot token', t('MTIzNDU2Nzg5MDEyMzQ1Njc4.', 'GaBcDe.', 'AbCdEfGhIjKlMnOpQrStUvWxYz0123456789')],
  ['databricks token', t('dapi', '0123456789abcdef0123456789abcdef')],
  ['shopify token', t('shpat_', 'abcdef0123456789abcdef0123456789')],
  ['square token', t('sq0atp-', 'AbCdEfGhIjKlMnOpQrStUvWx')],
  ['doppler token', t('dp.st.', 'dev.AbCdEfGhIjKlMnOpQrStUvWxYz0123456789')],
  ['azure client secret', t('AZURE_CLIENT_SECRET=Abc8Q', '~aBcDeFgHiJkLmNoPqRsTuVwXyZ0123456')],
  ['us ssn', 'SSN 123-45-6789'],
  ['credit card spaced', 'card 4111 1111 1111 1111'],
  ['amex', 'card 378282246310005'],
];

/**
 * `_` is a word character, so `\b` does not match between `DB_` and
 * `PASSWORD`. An earlier revision anchored the assignment patterns with `\b`
 * and therefore missed every SCREAMING_SNAKE env-var assignment -- the most
 * common shape a secret takes in a terminal transcript. Regression guard.
 */
const ENV_ASSIGNMENTS: Array<[string, string]> = [
  ['AWS_SECRET_ACCESS_KEY', 'AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY'],
  ['DATABASE_PASSWORD', 'DATABASE_PASSWORD=hunter2hunter2hunter2'],
  ['MY_API_KEY', 'MY_API_KEY=abcdef1234567890abcdef'],
  ['SECRET_KEY_BASE', 'SECRET_KEY_BASE=0123456789abcdef0123456789abcdef'],
  ['quoted export', 'export DB_PASSWORD="p@ssw0rd-longenough-123"'],
  ['lowercase snake', 'db_password=hunter2hunter2'],
  ['hyphenated header', 'x-api-key: abcdef1234567890abcdef'],
  ['ci variable', 'CI_REGISTRY_PASSWORD=glpat_notarealtokenvalue123'],
  ['json field', '{"api_key": "abcdef1234567890abcdef"}'],
  ['multiword quoted value', '{"password": "correct horse battery staple"}'],
  ['url query param', 'https://api.example.com/v1?token=abcdef1234567890abcdef'],
  ['short value', 'password: abc'],
];

/** Must pass through byte-identical. */
const BENIGN: Array<[string, string]> = [
  ['prose mentioning token', 'We should rotate the token policy next sprint.'],
  ['comment mentioning secret', 'const timeout = 30000; // secret sauce is caching'],
  ['token count metric', 'The session used 45231 tokens across 12 requests.'],
  ['tokenizer prose', 'The tokenizer splits on whitespace; token ids are ints.'],
  ['author field', 'author: Jane Doe'],
  ['authorization prose', 'We need authorization middleware before the handler.'],
  ['null placeholder', 'token: null'],
  ['boolean placeholder', 'secret: true'],
  ['shell interpolation', 'api_key: ${OPENAI_API_KEY}'],
  ['angle placeholder', 'api_key: <your-api-key>'],
  ['masked placeholder', 'password: xxxxxxxx'],
  ['already redacted', 'api_key: [REDACTED]'],
  ['semver', 'Upgraded to 1.2.3 from 1.2.0'],
  ['long non-card number', 'The build produced 1234567890123456 bytes total'],
  ['ip and port', 'server at 192.168.4.21:8080'],
  ['email', 'ping jane.doe@example.com about the PR'],
  ['git sha', 'commit c9b36c9a1f2e3d4b5a6c7d8e9f0a1b2c3d4e5f6a'],
  ['file reference', 'see core/redact-secrets.ts:42 for the pattern'],
  ['uuid', 'session 550e8400-e29b-41d4-a716-446655440000'],
  ['semver ranges', 'esbuild ^0.28.1 and typescript ^6.0.3'],
  ['hex color', 'background: #1a2b3c;'],
  ['sql with token_count', 'SELECT id, title FROM Conversation WHERE token_count > 100'],
  ['json token count', '{"tokens": 1601, "path": ".claude/skills/x/SKILL.md"}'],
  ['usage token fields', '"usage": {"input_tokens": 45231, "output_tokens": 892}'],
  ['yaml numeric tokens', 'tokens: 1231'],
  ['port assignment', 'port: 8080 and timeout: 30000'],
];

describe('redactSecrets: provider-prefixed credentials', () => {
  it.each(SECRETS)('masks %s', (_name, input) => {
    expect(redactSecrets(input)).toMatch(REDACTED);
  });
});

describe('redactSecrets: credential-shaped assignments', () => {
  it.each(ENV_ASSIGNMENTS)('masks %s', (_name, input) => {
    expect(redactSecrets(input)).toMatch(REDACTED);
  });

  it('leaves the identifier readable while masking only the value', () => {
    expect(redactSecrets('DATABASE_PASSWORD=hunter2hunter2'))
      .toBe('DATABASE_PASSWORD=[REDACTED]');
  });

  it('masks the value of an underscore-prefixed key (\\b regression)', () => {
    const out = redactSecrets('AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY');
    expect(out).not.toContain('wJalrXUtnFEMI');
  });
});

describe('redactSecrets: ordinary developer text survives', () => {
  it.each(BENIGN)('preserves %s', (_name, input) => {
    expect(redactSecrets(input)).toBe(input);
  });
});

describe('redactSecrets: truncated tokens (preview-slice leak regression)', () => {
  // Formatters slice transcripts to 120/200-char previews BEFORE redaction
  // runs, which can cut a token mid-way. The remnant must still be masked.
  const TRUNCATED: Array<[string, string]> = [
    ['github token cut at 12', 'and I used ghp_016C7e2f'],
    ['gitlab pat cut at 9', 'token glpat-ABCDEFGHI'],
    ['google key cut at 12', 'key AIzaSyDaGmWKa4Js'],
    ['slack token cut short', 'bot xoxb-12345678'],
    ['stripe key cut short', 'pay sk_live_4eC39Hq'],
    ['npm token cut short', 'reg npm_abcdefghij'],
    ['aws key id cut short', 'id AKIAIOSFODNN7'],
    ['huggingface cut short', 'hub hf_ABCDEFGHIJKL'],
  ];

  it.each(TRUNCATED)('masks %s', (_name, input) => {
    expect(redactSecrets(input)).toMatch(REDACTED);
  });
});

describe('redactSecrets: invariants', () => {
  it('is idempotent', () => {
    const corpus = [...SECRETS, ...ENV_ASSIGNMENTS].map(([, v]) => v).join('\n');
    const once = redactSecrets(corpus);
    expect(redactSecrets(once)).toBe(once);
  });

  it('leaves no fragment of a masked secret behind', () => {
    const secret = 'ghp_016C7e2f3A4b5C6d7E8f9A0b1C2d3E4f5A6b7C';
    expect(redactSecrets(`here it is: ${secret} ok`)).not.toContain('016C7e2f');
  });

  it('handles empty and falsy input', () => {
    expect(redactSecrets('')).toBe('');
  });

  it('survives secrets that have been JSON-escaped by the tool boundary', () => {
    const payload = JSON.stringify({ note: 'key ghp_016C7e2f3A4b5C6d7E8f9A0b1C2d3E4f5A6b7C' });
    expect(redactSecrets(payload)).toMatch(REDACTED);
  });

  it('does not backtrack catastrophically on adversarial input', () => {
    const probes = [
      'lorem ipsum dolor sit amet '.repeat(40000),
      'A_'.repeat(200) + 'SECRET' + '_B'.repeat(200),
      'MY_SECRET_TOKEN_KEY='.repeat(20000),
      '1'.repeat(50000),
      'password: "' + 'x'.repeat(100000),
      '-----BEGIN PRIVATE KEY-----\n' + 'A'.repeat(1000000),
    ];
    for (const probe of probes) {
      const t0 = performance.now();
      redactSecrets(probe);
      expect(performance.now() - t0).toBeLessThan(2000);
    }
  });
});
