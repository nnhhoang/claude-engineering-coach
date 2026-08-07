import { describe, it, expect } from 'vitest';
import { buildUsageIndex, computeSkillRoi, computeHarnessHealth, nodeNames, commandsInText } from '../mcp/skillmap-analytics';
import type { SmNode, SmIssue } from '../mcp/skillmap-bridge';
import type { Session } from '../core/types';

/** Minimal session fixture with only the fields the usage index reads. */
function session(over: {
  id: string; workspace?: string; harness?: string;
  reqs: Array<{ ts?: number; skills?: string[]; slash?: string }>;
}): Session {
  return {
    sessionId: over.id,
    workspaceId: over.workspace ?? 'ws1',
    workspaceName: over.workspace ?? 'ws1',
    harness: over.harness ?? 'Claude',
    requests: over.reqs.map(r => ({
      timestamp: r.ts ?? 1_754_000_000_000,
      skillsUsed: r.skills ?? [],
      slashCommand: r.slash ?? '',
    })),
  } as unknown as Session;
}

function node(over: Partial<SmNode> & { path: string; kind: string }): SmNode {
  return { provider: 'claude', tokens: { frontmatter: 0, body: 100, total: 100 }, ...over };
}

describe('buildUsageIndex', () => {
  it('aggregates invocations, sessions, last-used per skill and command', () => {
    const idx = buildUsageIndex([
      session({ id: 's1', reqs: [{ skills: ['graphify'], ts: 1000 }, { skills: ['graphify'], ts: 3000 }] }),
      session({ id: 's2', reqs: [{ skills: ['graphify'], ts: 2000 }, { slash: 'plan', ts: 2500 }] }),
    ]);
    const g = idx.get('skill:graphify')!;
    expect(g.invocations).toBe(3);
    expect(g.sessionCount).toBe(2);
    expect(g.lastUsedMs).toBe(3000);
    expect(idx.get('command:plan')!.invocations).toBe(1);
  });

  it('is case-insensitive on names and applies date/workspace filters', () => {
    const sessions = [
      session({ id: 's1', workspace: 'alpha', reqs: [{ skills: ['Graphify'], ts: 1000 }] }),
      session({ id: 's2', workspace: 'beta', reqs: [{ skills: ['graphify'], ts: 5000 }] }),
    ];
    expect(buildUsageIndex(sessions).get('skill:graphify')!.invocations).toBe(2);
    expect(buildUsageIndex(sessions, { workspaceId: 'alpha' }).get('skill:graphify')!.invocations).toBe(1);
    expect(buildUsageIndex(sessions, { fromMs: 2000 }).get('skill:graphify')!.invocations).toBe(1);
    expect(buildUsageIndex(sessions, { toMs: 2000 }).get('skill:graphify')!.invocations).toBe(1);
  });

  it('ignores requests with null timestamps when a date filter is set', () => {
    const s = session({ id: 's1', reqs: [{ skills: ['x'] }] });
    (s.requests[0] as { timestamp: number | null }).timestamp = null;
    expect(buildUsageIndex([s], { fromMs: 1 }).size).toBe(0);
    expect(buildUsageIndex([s]).get('skill:x')!.invocations).toBe(1);
  });
});

describe('commandsInText (Claude transcript command detection)', () => {
  it('extracts command-name blocks and bare leading-slash invocations', () => {
    expect(commandsInText('<command-name>/model</command-name> args')).toEqual(['model']);
    expect(commandsInText('/coach:summary last week')).toEqual(['coach:summary']);
    expect(commandsInText('use the /tmp/foo path please')).toEqual([]);
    expect(commandsInText('plain prose with no commands')).toEqual([]);
  });

  it('feeds the usage index when slashCommand is empty', () => {
    const s = session({ id: 's1', reqs: [{ ts: 100 }] });
    (s.requests[0] as { messageText?: string }).messageText = '<command-name>/plan-review</command-name>';
    expect(buildUsageIndex([s]).get('command:plan-review')!.invocations).toBe(1);
  });
});

describe('nodeNames', () => {
  it('derives the skill name from its directory for SKILL.md layouts', () => {
    expect(nodeNames(node({ path: '.claude/skills/graphify/SKILL.md', kind: 'skill' }))).toContain('graphify');
  });

  it('derives the command name from the basename and includes title/frontmatter.name', () => {
    const names = nodeNames(node({
      path: '.claude/commands/publish.md', kind: 'command',
      title: 'Publish', frontmatter: { name: 'pub' },
    }));
    expect(names).toEqual(expect.arrayContaining(['publish', 'pub']));
  });
});

describe('computeSkillRoi', () => {
  const mapNodes = [
    node({ path: '.claude/skills/graphify/SKILL.md', kind: 'skill', tokens: { frontmatter: 0, body: 900, total: 900 } }),
    node({ path: '.claude/skills/unused-heavy/SKILL.md', kind: 'skill', tokens: { frontmatter: 0, body: 5000, total: 5000 } }),
    node({ path: '.claude/commands/plan.md', kind: 'command', tokens: { frontmatter: 0, body: 50, total: 50 } }),
    node({ path: '.claude/commands/idle.md', kind: 'command', tokens: { frontmatter: 0, body: 40, total: 40 } }),
    node({ path: 'README.md', kind: 'markdown', tokens: { frontmatter: 0, body: 9999, total: 9999 } }),
  ];

  const usage = buildUsageIndex([
    session({ id: 's1', reqs: [{ skills: ['graphify'] }, { slash: 'plan' }, { skills: ['ghost-skill'] }] }),
  ]);

  const roi = computeSkillRoi(mapNodes, usage);

  it('classifies active, dormant, dead-weight, and unmapped usage', () => {
    const byName = Object.fromEntries(roi.rows.map(r => [r.name, r.verdict]));
    expect(byName['graphify']).toBe('active');
    expect(byName['plan']).toBe('active');
    expect(byName['unused-heavy']).toBe('dead-weight');   // unused + top token quartile
    expect(byName['idle']).toBe('dormant');
    expect(byName['ghost-skill']).toBe('unmapped-usage'); // invoked, not in map
  });

  it('excludes non-invocable kinds from ROI and totals', () => {
    expect(roi.rows.find(r => r.path === 'README.md')).toBeUndefined();
    expect(roi.totals.mappedNodes).toBe(4);
    expect(roi.totals.mappedTokens).toBe(900 + 5000 + 50 + 40);
  });

  it('computes reclaimable dormant tokens', () => {
    expect(roi.totals.activeTokens).toBe(950);
    expect(roi.totals.dormantTokens).toBe(5040);
    expect(roi.totals.unmappedUsageCount).toBe(1);
  });

  it('sorts most-actionable first (dead-weight before active)', () => {
    expect(roi.rows[0].verdict).toBe('dead-weight');
    expect(roi.rows[roi.rows.length - 1].verdict).toBe('active');
  });
});

describe('computeHarnessHealth', () => {
  const issues: SmIssue[] = [
    { analyzerId: 'reference-broken', severity: 'error', nodeIds: ['AGENTS.md'], message: 'broken' },
    { analyzerId: 'name-reserved', severity: 'warn', nodeIds: ['.claude/commands/init.md'], message: 'reserved' },
  ];

  it('scores a fully-used clean map as A-grade', () => {
    const nodes = [node({ path: '.claude/commands/plan.md', kind: 'command', tokens: { frontmatter: 0, body: 50, total: 50 } })];
    const usage = buildUsageIndex([session({ id: 's1', reqs: [{ slash: 'plan' }] })]);
    const health = computeHarnessHealth(nodes, [], computeSkillRoi(nodes, usage));
    expect(health.score).toBeGreaterThanOrEqual(90);
    expect(health.grade).toBe('A');
    expect(health.topActions[0]).toMatch(/no action needed/i);
  });

  it('penalizes issues and dormant weight, and names concrete actions', () => {
    const nodes = [
      node({ path: '.claude/skills/dead/SKILL.md', kind: 'skill', tokens: { frontmatter: 0, body: 4000, total: 4000 } }),
      node({ path: '.claude/commands/plan.md', kind: 'command', tokens: { frontmatter: 0, body: 50, total: 50 } }),
    ];
    const usage = buildUsageIndex([session({ id: 's1', reqs: [{ slash: 'plan' }] })]);
    const health = computeHarnessHealth(nodes, issues, computeSkillRoi(nodes, usage));
    expect(health.score).toBeLessThan(60);
    expect(health.topActions.join(' ')).toMatch(/dead/);
    expect(health.topActions.join(' ')).toMatch(/1 map error/);
  });

  it('scores an empty map conservatively, not perfectly', () => {
    const health = computeHarnessHealth([], [], computeSkillRoi([], new Map()));
    expect(health.breakdown.usageEfficiency.score).toBe(50);
    expect(health.breakdown.adoption.score).toBe(50);
  });
});
