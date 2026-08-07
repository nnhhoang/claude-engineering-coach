import { describe, it, expect } from 'vitest';
import { Analyzer } from '../core/analyzer';
import { TOOL_DEFS, runTool, parseFilter, DEFAULT_WINDOW_DAYS } from '../mcp/tool-defs';

const EXPECTED = [
  'coach_summary', 'coach_activity', 'coach_credits', 'coach_codeProduction',
  'coach_flow', 'coach_patterns', 'coach_insights', 'coach_wellbeing',
  'coach_workflows', 'coach_harnessComparison', 'coach_sessions', 'coach_contextHealth',
  'coach_map', 'coach_mapIssues', 'coach_skillRoi', 'coach_harnessHealth',
  'coach_trust',
];

/** Map tools need a real directory as workspaceRoot; everything else takes {}. */
const TOOL_ARGS: Record<string, Record<string, unknown>> = {
  coach_map: { workspaceRoot: process.cwd() },
  coach_mapIssues: { workspaceRoot: process.cwd() },
  coach_skillRoi: { workspaceRoot: process.cwd() },
  coach_harnessHealth: { workspaceRoot: process.cwd() },
};

describe('tool-defs', () => {
  it('defines exactly the 17 coach tools with object schemas', () => {
    expect(TOOL_DEFS.map(t => t.name)).toEqual(EXPECTED);
    for (const t of TOOL_DEFS) {
      expect(t.description.length).toBeGreaterThan(0);
      expect((t.inputSchema as any).type).toBe('object');
    }
  });

  it('runTool returns parseable JSON for every tool against an empty analyzer', async () => {
    const analyzer = new Analyzer([]);
    for (const name of EXPECTED) {
      const out = await runTool(analyzer, name, TOOL_ARGS[name] ?? {});
      expect(() => JSON.parse(out)).not.toThrow();
    }
  });

  it('runTool rejects on unknown tool', async () => {
    const analyzer = new Analyzer([]);
    await expect(runTool(analyzer, 'coach_nope', {})).rejects.toThrow();
  });

  it('parseFilter injects a 90-day default fromDate when none given', () => {
    const now = new Date('2026-06-22T00:00:00Z');
    const f = parseFilter({}, now);
    expect(f.fromDate).toBe('2026-03-24'); // 2026-06-22 minus 90 days
    expect(DEFAULT_WINDOW_DAYS).toBe(90);
  });

  it('parseFilter preserves explicit dates and passes through workspace/harness', () => {
    const f = parseFilter({ fromDate: '2026-01-01', toDate: '2026-02-01', harness: 'Claude' });
    expect(f).toEqual({ fromDate: '2026-01-01', toDate: '2026-02-01', harness: 'Claude' });
  });
});
