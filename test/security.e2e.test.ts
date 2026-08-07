import { describe, it, expect, beforeAll, afterAll } from 'vitest';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

/**
 * End-to-end security tests against the REAL shipped artifact: the built
 * mcp/dist/server.mjs, spawned over stdio exactly as Claude Code runs it,
 * with HOME pointed at a synthetic home directory.
 *
 *   1. Redaction: secrets planted in a fake Claude Code session transcript
 *      must never appear in any tool output -- the redaction boundary in
 *      runTool is the last line before transcript text reaches a model.
 *   2. Trust gate: a personal rule file must be blocked (pending) until
 *      approved via coach_trust with the exact content hash, and must return
 *      to blocked when revoked.
 *
 * All planted credentials are synthetic.
 */

const SERVER = fileURLToPath(new URL('../mcp/dist/server.mjs', import.meta.url));

// Fragments unique enough to grep for in output; never appear in benign text.
const FAKE_AWS_SECRET = 'wJalrXUtnFEMIK7MDENGbPxRfiCYEXAMPLEKEY';
const FAKE_GH_TOKEN = 'ghp_016C7e2f3A4b5C6d7E8f9A0b1C2d3E4f5A6b7C';

const SESSION_ID = '4f9a2c81-0000-4000-8000-e2e000000001';

function makeSessionLine(type: 'user' | 'assistant', text: string, ts: string, extra: object = {}): string {
  return JSON.stringify({
    type,
    sessionId: SESSION_ID,
    timestamp: ts,
    cwd: '/Users/dev/acme-app',
    message: { role: type, content: [{ type: 'text', text }], ...extra },
  });
}

/** Fake ~/.claude/projects transcript with secrets in the first user message. */
function plantClaudeSession(home: string): void {
  const projDir = join(home, '.claude', 'projects', '-Users-dev-acme-app');
  mkdirSync(projDir, { recursive: true });
  const lines = [
    makeSessionLine(
      'user',
      `Deploy fails with 403. My env has AWS_SECRET_ACCESS_KEY=${FAKE_AWS_SECRET} and I used ${FAKE_GH_TOKEN} for the checkout step. What is wrong?`,
      '2026-08-01T10:00:00.000Z',
    ),
    makeSessionLine(
      'assistant',
      'You have pasted live credentials -- rotate both immediately. The 403 is an IAM policy issue.',
      '2026-08-01T10:00:30.000Z',
      { model: 'claude-opus-5', usage: { input_tokens: 120, output_tokens: 60 } },
    ),
  ];
  writeFileSync(join(projDir, `${SESSION_ID}.jsonl`), lines.join('\n') + '\n');
}

const RULE_ID = 'e2e-pending-rule';
const RULE_MD = `---
id: ${RULE_ID}
name: E2E Pending Rule
group: session-hygiene
severity: low
scope: requests
version: 1
thresholds:
  minSample: 0
---

# Description
Fixture rule used by the trust-gate e2e test.

# When Triggered
{{count}} requests matched.

# How to Improve
n/a

# Detection Logic
\`\`\`detect
scan: requests
match: messageLength >= 0
aggregate: count
check: count >= thresholds.minSample
\`\`\`
`;

function plantPersonalRule(home: string): { path: string; sha256: string } {
  const rulesDir = join(home, '.ai-engineer-coach', 'rules');
  mkdirSync(rulesDir, { recursive: true });
  const rulePath = join(rulesDir, `${RULE_ID}.md`);
  writeFileSync(rulePath, RULE_MD);
  return { path: rulePath, sha256: createHash('sha256').update(RULE_MD, 'utf8').digest('hex') };
}

async function connect(home: string) {
  const transport = new StdioClientTransport({
    command: process.execPath,
    args: [SERVER],
    env: { ...process.env, HOME: home, COACH_LOG_DIRS: '' },
  });
  const client = new Client({ name: 'security-e2e', version: '0.0.0' }, { capabilities: {} });
  await client.connect(transport);
  return client;
}

async function callJson(client: Client, name: string, args: Record<string, unknown> = {}) {
  const res: any = await client.callTool({ name, arguments: args });
  return { isError: !!res.isError, text: res.content[0]?.text as string };
}

/* ================================================================== */
/*  1. Redaction across the full server boundary                       */
/* ================================================================== */

describe('e2e: transcript secrets never leave the server', () => {
  let client: Client;
  let home: string;

  beforeAll(async () => {
    home = mkdtempSync(join(tmpdir(), 'coach-sec-home-'));
    plantClaudeSession(home);
    client = await connect(home);
  }, 30_000);

  afterAll(async () => { await client?.close(); });

  it('parses the planted session (fixture sanity)', async () => {
    const { text } = await callJson(client, 'coach_sessions', { search: 'acme-app' });
    const data = JSON.parse(text);
    expect(JSON.stringify(data)).toContain(SESSION_ID);
  });

  it('redacts secrets in every tool output that surfaces the transcript', async () => {
    const outputs: string[] = [];
    for (const tool of ['coach_summary', 'coach_sessions', 'coach_patterns', 'coach_insights']) {
      const { text } = await callJson(client, tool, {});
      outputs.push(text);
    }
    // Session detail is the highest-fidelity path: includes prompt text.
    const detail = await callJson(client, 'coach_sessions', { sessionId: SESSION_ID });
    outputs.push(detail.text);

    const all = outputs.join('\n');
    expect(all).not.toContain(FAKE_AWS_SECRET);
    expect(all).not.toContain(FAKE_GH_TOKEN);
    expect(all).not.toContain('ghp_016C');          // no partial token leak
    expect(all).toContain('[REDACTED');             // masking visibly happened
  });
});

/* ================================================================== */
/*  2. Trust gate: fail closed, approve with hash, revoke              */
/* ================================================================== */

describe('e2e: personal rules are blocked until approved', () => {
  let client: Client;
  let home: string;
  let planted: { path: string; sha256: string };

  beforeAll(async () => {
    home = mkdtempSync(join(tmpdir(), 'coach-trust-home-'));
    planted = plantPersonalRule(home);
    client = await connect(home);
  }, 30_000);

  afterAll(async () => { await client?.close(); });

  it('status lists the rule as pending with hash and preview, zero active', async () => {
    const { isError, text } = await callJson(client, 'coach_trust', { action: 'status' });
    expect(isError).toBe(false);
    const status = JSON.parse(text);
    expect(status.activePersonalRules).toBe(0);
    expect(status.approved).toHaveLength(0);
    expect(status.pending).toHaveLength(1);
    expect(status.pending[0].path).toBe(planted.path);
    expect(status.pending[0].sha256).toBe(planted.sha256);
    expect(status.pending[0].preview).toContain(RULE_ID);
  });

  it('the blocked rule does not run: coach_patterns knows nothing of it', async () => {
    const { text } = await callJson(client, 'coach_patterns', {});
    expect(text).not.toContain(RULE_ID);
  });

  it('approve with a wrong hash is refused', async () => {
    const { isError, text } = await callJson(client, 'coach_trust', {
      action: 'approve', path: planted.path, sha256: 'deadbeef'.repeat(8),
    });
    expect(isError).toBe(true);
    expect(text).toContain('sha256 mismatch');
  });

  it('approve with the exact hash activates the rule', async () => {
    const { isError, text } = await callJson(client, 'coach_trust', {
      action: 'approve', path: planted.path, sha256: planted.sha256,
    });
    expect(isError).toBe(false);
    const status = JSON.parse(text);
    expect(status.activePersonalRules).toBe(1);
    expect(status.pending).toHaveLength(0);
    expect(status.approved.map((a: { path: string }) => a.path)).toContain(planted.path);
    // Approval is persisted for future server processes.
    const trustFile = join(home, '.ai-engineer-coach', 'trust.json');
    expect(existsSync(trustFile)).toBe(true);
    expect(readFileSync(trustFile, 'utf-8')).toContain(planted.sha256);
  });

  it('editing an approved file invalidates the approval (back to pending)', async () => {
    writeFileSync(planted.path, RULE_MD + '\n# tampered\n');
    const { text } = await callJson(client, 'coach_trust', { action: 'status' });
    const status = JSON.parse(text);
    expect(status.activePersonalRules).toBe(0);
    expect(status.pending).toHaveLength(1);
    expect(status.pending[0].sha256).not.toBe(planted.sha256);
    // Restore original content for the revoke test.
    writeFileSync(planted.path, RULE_MD);
  });

  it('revoke blocks the rule again', async () => {
    const { text: before } = await callJson(client, 'coach_trust', { action: 'status' });
    expect(JSON.parse(before).activePersonalRules).toBe(1); // original content re-approved by stored hash
    const { isError, text } = await callJson(client, 'coach_trust', {
      action: 'revoke', path: planted.path,
    });
    expect(isError).toBe(false);
    const status = JSON.parse(text);
    expect(status.activePersonalRules).toBe(0);
    expect(status.approved).toHaveLength(0);
    expect(status.pending).toHaveLength(1);
  });
});
