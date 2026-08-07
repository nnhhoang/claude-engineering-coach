import type { Analyzer } from '../core/analyzer';
import type { DateFilter } from '../core/types';
import { redactSecrets } from '../core/redact-secrets';
import { trustStatus, trustApprove, trustRevoke } from './trust.js';
import { smStatus, readMap, readIssues, readMermaid } from './skillmap-bridge.js';
import { buildUsageIndex, computeSkillRoi, computeHarnessHealth, type UsageFilter } from './skillmap-analytics.js';
import { getSessions } from './analyzer-cache.js';
import {
  formatSummary, formatActivity, formatCredits, formatCodeProduction,
  formatFlow, formatPatterns, formatInsights, formatWellbeing,
  formatWorkflows, formatHarnessComparison, formatSessions, formatContextHealth,
} from '../core/formatters';

export const DEFAULT_WINDOW_DAYS = 90;

export interface ToolDef {
  name: string;
  description: string;
  inputSchema: object;
}

const FILTER_PROPS = {
  fromDate: { type: 'string', description: 'ISO date (YYYY-MM-DD) for range start' },
  toDate: { type: 'string', description: 'ISO date (YYYY-MM-DD) for range end' },
  workspaceId: { type: 'string', description: 'Filter to a workspace ID' },
  harness: { type: 'string', description: 'Filter to an AI tool (e.g. "Claude", "Codex", "OpenCode", "VS Code")' },
} as const;

const FILTER_SCHEMA = { type: 'object', properties: { ...FILTER_PROPS } };

/** Format a Date as YYYY-MM-DD (UTC). */
function isoDay(d: Date): string {
  return d.toISOString().slice(0, 10);
}

export function parseFilter(input: Record<string, unknown>, now: Date = new Date()): DateFilter {
  const f: DateFilter = {};
  if (typeof input.fromDate === 'string') f.fromDate = input.fromDate;
  if (typeof input.toDate === 'string') f.toDate = input.toDate;
  if (typeof input.workspaceId === 'string') f.workspaceId = input.workspaceId;
  if (typeof input.harness === 'string') f.harness = input.harness;
  // Default window: last DEFAULT_WINDOW_DAYS days when no explicit dates given.
  if (!f.fromDate && !f.toDate) {
    const from = new Date(now);
    from.setUTCDate(from.getUTCDate() - DEFAULT_WINDOW_DAYS);
    f.fromDate = isoDay(from);
  }
  return f;
}

type Runner = (analyzer: Analyzer, input: Record<string, unknown>) => unknown | Promise<unknown>;

/** Session-usage filter derived from the shared date/workspace tool inputs. */
function usageFilter(input: Record<string, unknown>): UsageFilter {
  const f = parseFilter(input);
  return {
    fromMs: f.fromDate ? Date.parse(`${f.fromDate}T00:00:00Z`) : undefined,
    toMs: f.toDate ? Date.parse(`${f.toDate}T23:59:59.999Z`) : undefined,
    workspaceId: f.workspaceId,
  };
}

const RUNNERS: Record<string, { def: ToolDef; run: Runner }> = {
  coach_summary: {
    def: { name: 'coach_summary', description: 'High-level summary of AI coding usage: session counts, recommendations, and top anti-patterns. Start here.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatSummary(a, parseFilter(i)),
  },
  coach_activity: {
    def: { name: 'coach_activity', description: 'Daily activity: requests, lines of code, sessions, and per-harness breakdown.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatActivity(a, parseFilter(i)),
  },
  coach_credits: {
    def: { name: 'coach_credits', description: 'AI credit usage with per-model breakdown, daily trend, and most expensive requests.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatCredits(a, parseFilter(i)),
  },
  coach_codeProduction: {
    def: { name: 'coach_codeProduction', description: 'Code production: AI vs user LOC, language breakdown, workspace distribution.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatCodeProduction(a, parseFilter(i)),
  },
  coach_flow: {
    def: { name: 'coach_flow', description: 'Flow state: deep-work scores, best hours, follow-up latency, session continuity.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatFlow(a, parseFilter(i)),
  },
  coach_patterns: {
    def: { name: 'coach_patterns', description: 'Detected anti-patterns and practice recommendations with severity and trends.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatPatterns(a, parseFilter(i)),
  },
  coach_insights: {
    def: { name: 'coach_insights', description: 'Advanced insights: learning velocity, intent classification, prompt maturity, sustainable pace.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatInsights(a, parseFilter(i)),
  },
  coach_wellbeing: {
    def: { name: 'coach_wellbeing', description: 'Work-life balance score, time distribution, weekend ratio, and burnout risk.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatWellbeing(a, parseFilter(i)),
  },
  coach_workflows: {
    def: { name: 'coach_workflows', description: 'Repeated workflow clusters that could be automated, with draft skill suggestions.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatWorkflows(a, parseFilter(i)),
  },
  coach_harnessComparison: {
    def: { name: 'coach_harnessComparison', description: 'Compare AI coding tools side-by-side: sessions, requests, LOC, models, cancel rates.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatHarnessComparison(a, parseFilter(i)),
  },
  coach_sessions: {
    def: {
      name: 'coach_sessions',
      description: 'Browse or search individual coding sessions. Use sessionId for detail, or page/search to browse.',
      inputSchema: {
        type: 'object',
        properties: {
          sessionId: { type: 'string', description: 'Detail for a specific session' },
          page: { type: 'number', description: 'Page number (1-based)' },
          pageSize: { type: 'number', description: 'Sessions per page (max 50)' },
          search: { type: 'string', description: 'Search workspace or message content' },
          ...FILTER_PROPS,
        },
      },
    },
    run: (a, i) => formatSessions(
      a,
      {
        sessionId: typeof i.sessionId === 'string' ? i.sessionId : undefined,
        page: typeof i.page === 'number' ? i.page : undefined,
        pageSize: typeof i.pageSize === 'number' ? i.pageSize : undefined,
        search: typeof i.search === 'string' ? i.search : undefined,
      },
      parseFilter(i),
    ),
  },
  coach_contextHealth: {
    def: { name: 'coach_contextHealth', description: 'Context management health: compaction, config scores, agentic readiness, instruction quality.', inputSchema: FILTER_SCHEMA },
    run: (a, i) => formatContextHealth(a, parseFilter(i)),
  },
  coach_map: {
    def: {
      name: 'coach_map',
      description:
        'The harness map (powered by skill-map): every skill, command, agent and markdown node in a project ' +
        'with token weights, link counts, and totals by kind. Reads the project\'s persisted .skill-map scan; ' +
        'pass refresh=true to rescan first. If skill-map is not installed or the project is not initialized, ' +
        'returns setup guidance instead of failing.',
      inputSchema: {
        type: 'object',
        required: ['workspaceRoot'],
        properties: {
          workspaceRoot: { type: 'string', description: 'Absolute path of the project to map' },
          refresh: { type: 'boolean', description: 'Run a fresh sm scan before reading (writes to the project\'s .skill-map state)' },
          mermaid: { type: 'boolean', description: 'Include a Mermaid rendering of the graph' },
        },
      },
    },
    run: async (_a, i) => {
      const root = String(i.workspaceRoot ?? '');
      const status = smStatus(root);
      if (status.state !== 'ready') return { status };
      const map = await readMap(root, i.refresh === true);
      const byKind: Record<string, { nodes: number; tokens: number }> = {};
      for (const n of map.nodes) {
        const k = (byKind[n.kind] ??= { nodes: 0, tokens: 0 });
        k.nodes++;
        k.tokens += n.tokens?.total ?? 0;
      }
      const topNodes = [...map.nodes]
        .sort((a, b) => (b.tokens?.total ?? 0) - (a.tokens?.total ?? 0))
        .slice(0, 10)
        .map(n => ({ path: n.path, kind: n.kind, tokens: n.tokens?.total ?? 0 }));
      const out: Record<string, unknown> = {
        status,
        totals: { nodes: map.nodes.length, issues: map.issues?.length ?? 0 },
        byKind,
        topNodes,
      };
      if (i.mermaid === true) out.mermaid = (await readMermaid(root)).slice(0, 20_000);
      return out;
    },
  },
  coach_mapIssues: {
    def: {
      name: 'coach_mapIssues',
      description:
        'Deterministic harness-map issues from skill-map\'s analyzers: trigger collisions, broken references, ' +
        'reserved names, orphans. Each issue carries the affected files and a suggested fix.',
      inputSchema: {
        type: 'object',
        required: ['workspaceRoot'],
        properties: { workspaceRoot: { type: 'string', description: 'Absolute path of the mapped project' } },
      },
    },
    run: async (_a, i) => {
      const root = String(i.workspaceRoot ?? '');
      const status = smStatus(root);
      if (status.state !== 'ready') return { status };
      const issues = await readIssues(root);
      return {
        status,
        counts: {
          errors: issues.filter(x => x.severity === 'error').length,
          warnings: issues.filter(x => x.severity !== 'error').length,
        },
        issues,
      };
    },
  },
  coach_skillRoi: {
    def: {
      name: 'coach_skillRoi',
      description:
        'Skill ROI: joins the harness map (what exists, and its token cost) with session transcripts ' +
        '(what you actually invoke). Surfaces active skills, dormant ones, dead weight worth deleting ' +
        '(with reclaimable token counts), and unmapped usage (sessions invoking things the map no longer has).',
      inputSchema: {
        type: 'object',
        required: ['workspaceRoot'],
        properties: {
          workspaceRoot: { type: 'string', description: 'Absolute path of the mapped project' },
          ...FILTER_PROPS,
        },
      },
    },
    run: async (_a, i) => {
      const root = String(i.workspaceRoot ?? '');
      const status = smStatus(root);
      if (status.state !== 'ready') return { status };
      const map = await readMap(root);
      const usage = buildUsageIndex(getSessions(), usageFilter(i));
      return { status, roi: computeSkillRoi(map.nodes, usage) };
    },
  },
  coach_harnessHealth: {
    def: {
      name: 'coach_harnessHealth',
      description:
        'One 0-100 harness health score with a letter grade: 40% map hygiene (skill-map issues), ' +
        '40% usage efficiency (share of invocable token weight actually used, from transcripts), ' +
        '20% adoption. Includes the top 3 concrete actions to raise it.',
      inputSchema: {
        type: 'object',
        required: ['workspaceRoot'],
        properties: {
          workspaceRoot: { type: 'string', description: 'Absolute path of the mapped project' },
          ...FILTER_PROPS,
        },
      },
    },
    run: async (_a, i) => {
      const root = String(i.workspaceRoot ?? '');
      const status = smStatus(root);
      if (status.state !== 'ready') return { status };
      const map = await readMap(root);
      const usage = buildUsageIndex(getSessions(), usageFilter(i));
      const roi = computeSkillRoi(map.nodes, usage);
      return { status, health: computeHarnessHealth(map.nodes, map.issues ?? [], roi) };
    },
  },
  coach_trust: {
    def: {
      name: 'coach_trust',
      description:
        'Review and control which personal rule files (~/.ai-engineer-coach/rules) may execute. ' +
        'Rule files contain detection DSL and are BLOCKED until approved here. ' +
        'Action "status" lists approved files and pending (blocked) files with a content preview and sha256. ' +
        'Action "approve" activates a pending file and requires its path plus the exact sha256 from status -- ' +
        'only call it after showing the user the pending file and receiving their explicit approval. ' +
        'Action "revoke" withdraws a previous approval and blocks the file again.',
      inputSchema: {
        type: 'object',
        properties: {
          action: { type: 'string', enum: ['status', 'approve', 'revoke'], description: 'Defaults to "status"' },
          path: { type: 'string', description: 'Absolute path of the rule file (approve / revoke)' },
          sha256: { type: 'string', description: 'Content hash from the status listing (approve only)' },
        },
      },
    },
    run: (_a, i) => {
      const action = typeof i.action === 'string' ? i.action : 'status';
      const p = typeof i.path === 'string' ? i.path : '';
      const hash = typeof i.sha256 === 'string' ? i.sha256 : '';
      if (action === 'approve') return trustApprove(p, hash);
      if (action === 'revoke') return trustRevoke(p);
      return trustStatus();
    },
  },
};

export const TOOL_DEFS: ToolDef[] = Object.values(RUNNERS).map(r => r.def);

/** Run a tool and return a redacted JSON string. Throws on unknown tool. */
export async function runTool(analyzer: Analyzer, name: string, input: Record<string, unknown>): Promise<string> {
  const entry = RUNNERS[name];
  if (!entry) throw new Error(`Unknown tool: ${name}`);
  const data = await entry.run(analyzer, input ?? {});
  return redactSecrets(JSON.stringify(data, null, 2));
}
