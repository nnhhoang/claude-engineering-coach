/**
 * Cross-product analytics: skill-map's config graph x coach's transcripts.
 *
 * skill-map knows what a harness HAS (every skill/command/agent file and its
 * token weight). Coach knows what you actually USE (skillsUsed / slashCommand
 * on every transcript request). Joining the two answers questions neither
 * side can alone:
 *
 *   - Skill ROI: which skills earn their context-window cost, which are
 *     dormant dead weight, and how many tokens deleting them reclaims.
 *   - Unmapped usage: skills invoked in sessions that no longer exist in the
 *     map (renamed/deleted -- stale habits or broken automation).
 *   - Harness health: one defensible 0-100 score from map hygiene,
 *     usage efficiency, and adoption.
 *
 * Everything here is a pure function over plain data -- no I/O -- so it is
 * unit-testable without the sm binary or session logs.
 */

import type { Session } from '../core/types';
import type { SmNode, SmIssue } from './skillmap-bridge.js';

/* ------------------------------------------------------------------ */
/*  Usage index: what the transcripts show being invoked               */
/* ------------------------------------------------------------------ */

export interface UsageEntry {
  name: string;
  kind: 'skill' | 'command';
  invocations: number;
  sessionCount: number;
  lastUsedMs: number | null;
  harnesses: string[];
  workspaces: string[];
}

export interface UsageFilter {
  fromMs?: number;
  toMs?: number;
  workspaceId?: string;
}

function keyOf(kind: 'skill' | 'command', name: string): string {
  return `${kind}:${name.toLowerCase()}`;
}

/**
 * Slash-command invocations visible in a request's message text. The VS Code
 * parser fills request.slashCommand, but Claude Code transcripts record
 * invocations inline instead: a `<command-name>/foo</command-name>` block, or
 * the raw `/foo ...` the user typed. Both forms are recognized here so
 * command ROI works across harnesses without touching the vendored parsers.
 */
const COMMAND_TAG_RE = /<command-name>\s*\/?([A-Za-z0-9][\w:-]*)\s*<\/command-name>/g;
const LEADING_SLASH_RE = /^\s*\/([A-Za-z][\w:-]*)/;

export function commandsInText(text: string): string[] {
  if (!text) return [];
  const found = new Set<string>();
  for (const m of text.matchAll(COMMAND_TAG_RE)) found.add(m[1]);
  if (found.size === 0) {
    const lead = LEADING_SLASH_RE.exec(text);
    if (lead) found.add(lead[1]);
  }
  return Array.from(found);
}

/** Aggregate per-skill / per-command usage out of coach's parsed sessions. */
export function buildUsageIndex(sessions: Session[], filter: UsageFilter = {}): Map<string, UsageEntry> {
  const index = new Map<string, UsageEntry>();
  const sessionsSeen = new Map<string, Set<string>>();

  const bump = (kind: 'skill' | 'command', rawName: string, s: Session, ts: number | null): void => {
    const name = rawName.trim();
    if (!name) return;
    const key = keyOf(kind, name);
    let entry = index.get(key);
    if (!entry) {
      entry = { name, kind, invocations: 0, sessionCount: 0, lastUsedMs: null, harnesses: [], workspaces: [] };
      index.set(key, entry);
      sessionsSeen.set(key, new Set());
    }
    entry.invocations++;
    if (ts !== null && (entry.lastUsedMs === null || ts > entry.lastUsedMs)) entry.lastUsedMs = ts;
    if (!entry.harnesses.includes(s.harness)) entry.harnesses.push(s.harness);
    if (s.workspaceName && !entry.workspaces.includes(s.workspaceName)) entry.workspaces.push(s.workspaceName);
    const seen = sessionsSeen.get(key)!;
    if (!seen.has(s.sessionId)) {
      seen.add(s.sessionId);
      entry.sessionCount++;
    }
  };

  for (const s of sessions) {
    if (filter.workspaceId && s.workspaceId !== filter.workspaceId && s.workspaceName !== filter.workspaceId) continue;
    for (const r of s.requests) {
      const ts = r.timestamp;
      if (filter.fromMs !== undefined && (ts === null || ts < filter.fromMs)) continue;
      if (filter.toMs !== undefined && (ts === null || ts > filter.toMs)) continue;
      for (const skill of r.skillsUsed) bump('skill', skill, s, ts);
      if (r.slashCommand) {
        bump('command', r.slashCommand, s, ts);
      } else {
        for (const cmd of commandsInText(r.messageText ?? '')) bump('command', cmd, s, ts);
      }
    }
  }
  return index;
}

/* ------------------------------------------------------------------ */
/*  ROI join: map nodes x usage                                        */
/* ------------------------------------------------------------------ */

export type RoiVerdict = 'active' | 'dormant' | 'dead-weight' | 'unmapped-usage';

export interface RoiRow {
  name: string;
  kind: string;
  path: string | null;      // null for unmapped-usage
  tokens: number;           // context cost per load (0 when unmapped)
  invocations: number;
  sessionCount: number;
  lastUsed: string | null;  // ISO date
  verdict: RoiVerdict;
  note: string;
}

export interface RoiReport {
  rows: RoiRow[];
  totals: {
    mappedNodes: number;
    mappedTokens: number;
    activeTokens: number;
    dormantTokens: number;   // the reclaimable headline number
    unmappedUsageCount: number;
  };
}

/** Candidate invocation names for a map node, lowercased. */
export function nodeNames(node: SmNode): string[] {
  const names = new Set<string>();
  const base = node.path.split('/').pop() ?? '';
  if (base.toLowerCase() === 'skill.md') {
    const dir = node.path.split('/').slice(-2, -1)[0];
    if (dir) names.add(dir.toLowerCase());
  } else {
    names.add(base.replace(/\.md$/i, '').toLowerCase());
  }
  if (node.title) names.add(node.title.toLowerCase());
  const fmName = node.frontmatter?.name;
  if (typeof fmName === 'string' && fmName) names.add(fmName.toLowerCase());
  return Array.from(names);
}

const INVOCABLE_KINDS = new Set(['skill', 'command']);

/**
 * Join map nodes with the usage index.
 *
 * Dead-weight = dormant AND in the top token quartile of invocable nodes:
 * the files whose deletion buys back the most context for zero observed
 * behavioral cost.
 */
export function computeSkillRoi(nodes: SmNode[], usage: Map<string, UsageEntry>): RoiReport {
  const invocable = nodes.filter(n => INVOCABLE_KINDS.has(n.kind));
  const tokensOf = (n: SmNode): number => n.tokens?.total ?? 0;

  const sortedTokens = invocable.map(tokensOf).sort((a, b) => a - b);
  const q3 = sortedTokens.length > 0 ? sortedTokens[Math.floor(sortedTokens.length * 0.75)] : Infinity;

  const rows: RoiRow[] = [];
  const matchedKeys = new Set<string>();
  let activeTokens = 0;
  let dormantTokens = 0;

  for (const node of invocable) {
    const kind = node.kind === 'skill' ? 'skill' : 'command';
    let entry: UsageEntry | undefined;
    for (const name of nodeNames(node)) {
      entry = usage.get(keyOf(kind as 'skill' | 'command', name));
      if (entry) { matchedKeys.add(keyOf(kind as 'skill' | 'command', name)); break; }
    }
    const tokens = tokensOf(node);
    if (entry) {
      activeTokens += tokens;
      rows.push({
        name: entry.name, kind: node.kind, path: node.path, tokens,
        invocations: entry.invocations, sessionCount: entry.sessionCount,
        lastUsed: entry.lastUsedMs ? new Date(entry.lastUsedMs).toISOString().slice(0, 10) : null,
        verdict: 'active',
        note: `Used in ${entry.sessionCount} session(s); earns its ${tokens} tokens.`,
      });
    } else {
      dormantTokens += tokens;
      const heavy = tokens >= q3 && tokens > 0;
      rows.push({
        name: nodeNames(node)[0] ?? node.path, kind: node.kind, path: node.path, tokens,
        invocations: 0, sessionCount: 0, lastUsed: null,
        verdict: heavy ? 'dead-weight' : 'dormant',
        note: heavy
          ? `Never invoked in the analyzed window AND in the top token quartile -- deleting reclaims ${tokens} tokens per load.`
          : 'Never invoked in the analyzed window.',
      });
    }
  }

  // Usage with no surviving map node: renamed/deleted skills still being called.
  let unmappedUsageCount = 0;
  for (const [key, entry] of usage) {
    if (matchedKeys.has(key)) continue;
    unmappedUsageCount++;
    rows.push({
      name: entry.name, kind: entry.kind, path: null, tokens: 0,
      invocations: entry.invocations, sessionCount: entry.sessionCount,
      lastUsed: entry.lastUsedMs ? new Date(entry.lastUsedMs).toISOString().slice(0, 10) : null,
      verdict: 'unmapped-usage',
      note: 'Invoked in sessions but absent from the map -- renamed, deleted, or defined in another project.',
    });
  }

  const severity: Record<RoiVerdict, number> = { 'dead-weight': 0, 'unmapped-usage': 1, dormant: 2, active: 3 };
  rows.sort((a, b) => severity[a.verdict] - severity[b.verdict] || b.tokens - a.tokens);

  return {
    rows,
    totals: {
      mappedNodes: invocable.length,
      mappedTokens: invocable.reduce((sum, n) => sum + tokensOf(n), 0),
      activeTokens,
      dormantTokens,
      unmappedUsageCount,
    },
  };
}

/* ------------------------------------------------------------------ */
/*  Harness health: one number leadership can track                    */
/* ------------------------------------------------------------------ */

export interface HarnessHealth {
  score: number;            // 0-100
  grade: 'A' | 'B' | 'C' | 'D' | 'F';
  breakdown: {
    mapHygiene: { score: number; detail: string };
    usageEfficiency: { score: number; detail: string };
    adoption: { score: number; detail: string };
  };
  topActions: string[];
}

/**
 * Transparent scoring, weights fixed:
 *   40% map hygiene      -- deterministic issues per node (errors weigh 3x)
 *   40% usage efficiency -- share of invocable token weight that is active
 *   20% adoption         -- share of invocable nodes actually used
 * Empty maps score conservatively (50) rather than perfectly: an unmapped
 * harness is unknown, not healthy.
 */
export function computeHarnessHealth(nodes: SmNode[], issues: SmIssue[], roi: RoiReport): HarnessHealth {
  const nodeCount = Math.max(nodes.length, 1);
  const errorCount = issues.filter(i => i.severity === 'error').length;
  const warnCount = issues.filter(i => i.severity !== 'error').length;
  const issueLoad = (errorCount * 3 + warnCount) / nodeCount;
  const mapHygiene = Math.round(Math.max(0, 100 - issueLoad * 100));

  const { mappedTokens, activeTokens, mappedNodes } = roi.totals;
  const usageEfficiency = mappedTokens > 0 ? Math.round((activeTokens / mappedTokens) * 100) : 50;
  const activeNodes = roi.rows.filter(r => r.verdict === 'active').length;
  const adoption = mappedNodes > 0 ? Math.round((activeNodes / mappedNodes) * 100) : 50;

  const score = Math.round(mapHygiene * 0.4 + usageEfficiency * 0.4 + adoption * 0.2);
  const grade = score >= 90 ? 'A' : score >= 75 ? 'B' : score >= 60 ? 'C' : score >= 40 ? 'D' : 'F';

  const topActions: string[] = [];
  const deadWeight = roi.rows.filter(r => r.verdict === 'dead-weight');
  if (deadWeight.length > 0) {
    topActions.push(
      `Delete or archive ${deadWeight.length} dead-weight file(s) (${deadWeight.map(r => r.name).slice(0, 3).join(', ')}${deadWeight.length > 3 ? ', ...' : ''}) to reclaim ${deadWeight.reduce((s, r) => s + r.tokens, 0)} tokens per load.`,
    );
  }
  if (errorCount > 0) {
    topActions.push(`Fix ${errorCount} map error(s): ${issues.filter(i => i.severity === 'error').map(i => i.analyzerId).slice(0, 3).join(', ')}.`);
  }
  const unmapped = roi.rows.filter(r => r.verdict === 'unmapped-usage');
  if (unmapped.length > 0) {
    topActions.push(`Reconcile ${unmapped.length} unmapped invocation(s) (${unmapped.map(r => r.name).slice(0, 3).join(', ')}) -- sessions call things the map no longer has.`);
  }
  if (topActions.length === 0) topActions.push('Map is clean and actively used -- no action needed.');

  return {
    score,
    grade,
    breakdown: {
      mapHygiene: { score: mapHygiene, detail: `${errorCount} error(s), ${warnCount} warning(s) across ${nodes.length} node(s).` },
      usageEfficiency: { score: usageEfficiency, detail: `${activeTokens} of ${mappedTokens} invocable tokens are in active use.` },
      adoption: { score: adoption, detail: `${activeNodes} of ${mappedNodes} invocable node(s) invoked in the analyzed window.` },
    },
    topActions: topActions.slice(0, 3),
  };
}
