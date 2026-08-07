import { describe, it, expect, beforeAll, afterAll } from 'vitest';
import { mkdtempSync, mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

/**
 * End-to-end: the skill-map integration through the real shipped server.
 *
 *   fixture harness project (skills + commands, sm-init'ed and scanned)
 *     x fake HOME transcripts (one skill invoked, one command invoked,
 *       the heavy skill never touched)
 *     -> coach_map / coach_mapIssues / coach_skillRoi / coach_harnessHealth
 *
 * Uses the repo's devDependency sm binary; skips cleanly if it is absent
 * (e.g. a minimal CI without optional deps).
 */

const SERVER = fileURLToPath(new URL('../mcp/dist/server.mjs', import.meta.url));
const SM_BIN = fileURLToPath(new URL('../node_modules/.bin/sm', import.meta.url));
const HAS_SM = existsSync(SM_BIN);

const SESSION_ID = '4f9a2c81-0000-4000-8000-e2e000000002';

function buildFixtureProject(): string {
  const proj = mkdtempSync(join(tmpdir(), 'coach-smproj-'));
  const skills = join(proj, '.claude', 'skills');
  const commands = join(proj, '.claude', 'commands');
  mkdirSync(join(skills, 'graphify'), { recursive: true });
  mkdirSync(join(skills, 'heavy-unused'), { recursive: true });
  mkdirSync(commands, { recursive: true });

  writeFileSync(join(skills, 'graphify', 'SKILL.md'),
    '---\nname: graphify\ndescription: Build a knowledge graph\n---\n\nShort skill body.\n');
  writeFileSync(join(skills, 'heavy-unused', 'SKILL.md'),
    '---\nname: heavy-unused\ndescription: Never invoked\n---\n\n' + 'Padding sentence for token weight. '.repeat(400));
  writeFileSync(join(commands, 'plan-review.md'),
    '---\ndescription: Review a plan\n---\n\nReview the plan in $ARGUMENTS.\n');
  writeFileSync(join(commands, 'idle-cmd.md'),
    '---\ndescription: Never used\n---\n\nDoes nothing anyone asks for.\n');

  execFileSync(SM_BIN, ['init'], { cwd: proj, timeout: 120_000, encoding: 'utf-8' });
  return proj;
}

function plantTranscript(home: string, projectDir: string): void {
  const projSlug = projectDir.replaceAll('/', '-');
  const dir = join(home, '.claude', 'projects', projSlug);
  mkdirSync(dir, { recursive: true });
  const line = (obj: object): string => JSON.stringify(obj);
  const lines = [
    // A user request that starts with a slash invocation (the parser drops
    // `<command-name>`-wrapped plumbing lines entirely, so command usage is
    // detected from the leading-slash text form), answered by an assistant
    // turn that invokes the graphify skill via the Skill tool.
    line({
      type: 'user', sessionId: SESSION_ID, timestamp: '2026-08-01T09:00:00.000Z', cwd: projectDir,
      message: { role: 'user', content: [{ type: 'text', text: '/plan-review the rollout plan and use the knowledge graph' }] },
    }),
    line({
      type: 'assistant', sessionId: SESSION_ID, timestamp: '2026-08-01T09:00:20.000Z',
      message: {
        role: 'assistant', model: 'claude-opus-5', usage: { input_tokens: 200, output_tokens: 90 },
        content: [
          { type: 'text', text: 'Reviewing via the graph.' },
          { type: 'tool_use', id: 'tu1', name: 'Skill', input: { skill: 'graphify', args: 'plan.md' } },
        ],
      },
    }),
  ];
  writeFileSync(join(dir, `${SESSION_ID}.jsonl`), lines.join('\n') + '\n');
}

describe.skipIf(!HAS_SM)('e2e: skill-map integration through the MCP server', () => {
  let client: Client;
  let project: string;

  beforeAll(async () => {
    project = buildFixtureProject();
    const home = mkdtempSync(join(tmpdir(), 'coach-smhome-'));
    plantTranscript(home, project);
    const transport = new StdioClientTransport({
      command: process.execPath,
      args: [SERVER],
      env: { ...process.env, HOME: home, COACH_LOG_DIRS: '', SKILL_MAP_BIN: SM_BIN },
    });
    client = new Client({ name: 'skillmap-e2e', version: '0.0.0' }, { capabilities: {} });
    await client.connect(transport);
  }, 120_000);

  afterAll(async () => { await client?.close(); });

  async function callJson(name: string, args: Record<string, unknown>) {
    const res: any = await client.callTool({ name, arguments: args });
    return { isError: !!res.isError, data: JSON.parse(res.content[0].text) };
  }

  it('coach_map reports nodes by kind with token weights', async () => {
    const { isError, data } = await callJson('coach_map', { workspaceRoot: project });
    expect(isError).toBe(false);
    expect(data.status.state).toBe('ready');
    expect(data.byKind.skill.nodes).toBe(2);
    expect(data.byKind.command.nodes).toBe(2);
    expect(data.topNodes[0].path).toContain('heavy-unused');
    expect(data.topNodes[0].tokens).toBeGreaterThan(1000);
  });

  it('coach_map returns setup guidance (not an error) for an unmapped project', async () => {
    const bare = mkdtempSync(join(tmpdir(), 'coach-bare-'));
    const { isError, data } = await callJson('coach_map', { workspaceRoot: bare });
    expect(isError).toBe(false);
    expect(data.status.state).toBe('not-initialized');
    expect(data.status.guidance).toContain('sm init');
  });

  it('coach_mapIssues returns the deterministic analyzer results', async () => {
    const { isError, data } = await callJson('coach_mapIssues', { workspaceRoot: project });
    expect(isError).toBe(false);
    expect(data.counts).toEqual({ errors: expect.any(Number), warnings: expect.any(Number) });
    expect(Array.isArray(data.issues)).toBe(true);
  });

  it('coach_skillRoi joins map cost with transcript usage', async () => {
    const { isError, data } = await callJson('coach_skillRoi', { workspaceRoot: project });
    expect(isError).toBe(false);
    const verdicts = Object.fromEntries(data.roi.rows.map((r: { name: string; verdict: string }) => [r.name, r.verdict]));
    expect(verdicts['graphify']).toBe('active');          // Skill tool_use in transcript
    expect(verdicts['plan-review']).toBe('active');       // command-name block in transcript
    expect(verdicts['heavy-unused']).toBe('dead-weight'); // dormant + heaviest
    expect(verdicts['idle-cmd']).toBe('dormant');
    expect(data.roi.totals.dormantTokens).toBeGreaterThan(1000);
  });

  it('coach_harnessHealth produces a graded score with concrete actions', async () => {
    const { isError, data } = await callJson('coach_harnessHealth', { workspaceRoot: project });
    expect(isError).toBe(false);
    expect(data.health.score).toBeGreaterThanOrEqual(0);
    expect(data.health.score).toBeLessThanOrEqual(100);
    expect(['A', 'B', 'C', 'D', 'F']).toContain(data.health.grade);
    // The dormant heavy skill must show up as the top action.
    expect(data.health.topActions.join(' ')).toContain('heavy-unused');
  });
});
