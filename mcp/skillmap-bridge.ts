/**
 * Bridge to the skill-map CLI (https://github.com/crystian/skill-map, MIT).
 *
 * skill-map scans a harness project's markdown ecosystem -- skills, agents,
 * commands, loose docs -- into a graph with per-node token weights, links,
 * and deterministic issues (trigger collisions, broken references, reserved
 * names). Coach consumes that graph through the CLI's documented `--json`
 * contract and joins it with its own transcript analytics.
 *
 * Design constraints, mirroring this repo's existing security posture:
 *   - The binary is resolved ONCE to an absolute path (env override ->
 *     workspace-local node_modules/.bin -> PATH probe). We never spawn a
 *     bare name with the workspace as cwd, so a repo cannot plant an `sm`
 *     binary that we then execute (same class of hardening as the sqlite3
 *     handling in core/parser-xcode.ts).
 *   - execFile with argv arrays -- no shell, ever.
 *   - Read-only by default: map reads come from skill-map's persisted scan
 *     DB (`sm list/check/graph` read; they do not write). A fresh `sm scan`
 *     mutates skill-map's own .skill-map/ state dir and runs only when the
 *     caller explicitly passes refresh=true.
 *   - Timeouts, output caps, and SIGKILL on overrun.
 *
 * skill-map is NOT vendored and NOT bundled: it is an optional runtime
 * engine. Every entry point degrades to a structured "how to enable this"
 * answer when the CLI or a project's .skill-map/ directory is missing --
 * absence is an onboarding moment, not an error.
 */

import { execFile, execFileSync } from 'node:child_process';
import * as fs from 'node:fs';
import * as path from 'node:path';
import * as os from 'node:os';

/* ------------------------------------------------------------------ */
/*  Types over skill-map's --json contract (spec/cli-contract.md)      */
/* ------------------------------------------------------------------ */

export interface SmNode {
  path: string;
  kind: string;            // 'skill' | 'command' | 'agent' | 'mcp' | 'markdown' | ...
  provider: string;        // 'claude' | 'codex' | 'markdown' | ...
  title?: string;
  description?: string;
  frontmatter?: Record<string, unknown>;
  tokens?: { frontmatter: number; body: number; total: number };
  bytes?: { frontmatter: number; body: number; total: number };
  linksOutCount?: number;
  linksInCount?: number;
  externalRefsCount?: number;
  modifiedAtMs?: number;
}

export interface SmIssue {
  analyzerId: string;
  severity: 'error' | 'warn' | string;
  nodeIds: string[];
  message: string;
  fix?: { summary?: string };
  data?: Record<string, unknown>;
}

export interface SmScanResult {
  schemaVersion?: string;
  nodes: SmNode[];
  links?: unknown[];
  issues?: SmIssue[];
  stats?: Record<string, unknown>;
}

export type SmStatus =
  | { state: 'ready'; binary: string; version: string }
  | { state: 'no-binary'; guidance: string }
  | { state: 'not-initialized'; binary: string; guidance: string };

/* ------------------------------------------------------------------ */
/*  Binary resolution                                                  */
/* ------------------------------------------------------------------ */

const EXEC_OPTS = {
  timeout: 60_000,
  killSignal: 'SIGKILL',
  maxBuffer: 50 * 1024 * 1024,
  encoding: 'utf-8',
} as const;

const INSTALL_GUIDANCE =
  'The harness map is powered by the skill-map CLI, which is not installed. ' +
  'Install it with `npm i -g @skill-map/cli`, then run `sm init` once inside the project you want mapped. ' +
  'Everything else in Coach works without it.';

function isExecutableFile(p: string): boolean {
  try { fs.accessSync(p, fs.constants.X_OK); return fs.statSync(p).isFile(); } catch { return false; }
}

/** Absolute path of `sm` found via the PATH env var, or null. */
function findOnPath(): string | null {
  const exts = process.platform === 'win32' ? ['.cmd', '.exe', ''] : [''];
  for (const dir of (process.env.PATH ?? '').split(path.delimiter)) {
    if (!dir) continue;
    for (const ext of exts) {
      const candidate = path.join(dir, `sm${ext}`);
      if (isExecutableFile(candidate)) return candidate;
    }
  }
  return null;
}

let resolvedBinary: string | null | undefined;

/**
 * Resolve the sm binary to an absolute path. Order: SKILL_MAP_BIN env
 * override, the workspace's own node_modules/.bin, then PATH. Cached for
 * the process lifetime (call resetBinaryCache in tests).
 */
export function resolveSmBinary(workspaceRoot?: string): string | null {
  if (resolvedBinary !== undefined) return resolvedBinary;
  const candidates: string[] = [];
  if (process.env.SKILL_MAP_BIN) candidates.push(process.env.SKILL_MAP_BIN);
  if (workspaceRoot) candidates.push(path.join(workspaceRoot, 'node_modules', '.bin', 'sm'));
  const onPath = findOnPath();
  if (onPath) candidates.push(onPath);
  resolvedBinary = candidates.find(isExecutableFile) ?? null;
  return resolvedBinary;
}

export function resetBinaryCache(): void {
  resolvedBinary = undefined;
}

/* ------------------------------------------------------------------ */
/*  Execution                                                          */
/* ------------------------------------------------------------------ */

function assertWorkspaceRoot(workspaceRoot: string): string {
  const resolved = path.resolve(workspaceRoot);
  if (!fs.existsSync(resolved) || !fs.statSync(resolved).isDirectory()) {
    throw new Error(`workspaceRoot is not a directory: ${workspaceRoot}`);
  }
  return resolved;
}

function smExec(binary: string, args: string[], cwd: string): Promise<string> {
  return new Promise((resolve, reject) => {
    execFile(binary, args, { ...EXEC_OPTS, cwd }, (err, stdout, stderr) => {
      if (err) {
        reject(new Error(`sm ${args.join(' ')} failed: ${(stderr || err.message).slice(0, 500)}`));
      } else {
        resolve(stdout);
      }
    });
  });
}

function parseJson<T>(raw: string, what: string): T {
  try {
    return JSON.parse(raw) as T;
  } catch {
    throw new Error(`sm returned unparseable JSON for ${what} (first 200 chars): ${raw.slice(0, 200)}`);
  }
}

/* ------------------------------------------------------------------ */
/*  Public surface                                                     */
/* ------------------------------------------------------------------ */

export function hasSkillMapDir(workspaceRoot: string): boolean {
  return fs.existsSync(path.join(path.resolve(workspaceRoot), '.skill-map'));
}

/** Availability triage for a workspace: ready / no-binary / not-initialized. */
export function smStatus(workspaceRoot: string): SmStatus {
  const root = assertWorkspaceRoot(workspaceRoot);
  const binary = resolveSmBinary(root);
  if (!binary) return { state: 'no-binary', guidance: INSTALL_GUIDANCE };
  if (!hasSkillMapDir(root)) {
    return {
      state: 'not-initialized',
      binary,
      guidance:
        `${root} has no .skill-map/ directory. Run \`sm init\` in that project once ` +
        '(bootstraps the map and performs the first scan); Coach reads it from then on.',
    };
  }
  let version = 'unknown';
  try {
    // Probe from a neutral cwd; --version reads nothing from the project.
    version = execFileSync(binary, ['--version'], { ...EXEC_OPTS, timeout: 10_000, cwd: os.tmpdir() }).trim();
  } catch { /* leave 'unknown' -- status is still ready */ }
  return { state: 'ready', binary, version };
}

/**
 * Read the persisted map. With refresh=true, runs `sm scan --json` first
 * (rescans the tree and updates skill-map's own state dir -- the one
 * sanctioned mutation, explicit opt-in only). Otherwise reads are pure.
 */
export async function readMap(workspaceRoot: string, refresh = false): Promise<SmScanResult> {
  const root = assertWorkspaceRoot(workspaceRoot);
  const status = smStatus(root);
  if (status.state !== 'ready') throw new Error(status.guidance);

  if (refresh) {
    const raw = await smExec(status.binary, ['scan', '--json'], root);
    return parseJson<SmScanResult>(raw, 'scan');
  }
  const [nodesRaw, issuesRaw] = await Promise.all([
    smExec(status.binary, ['list', '--json'], root),
    smExec(status.binary, ['check', '--json'], root),
  ]);
  return {
    nodes: parseJson<SmNode[]>(nodesRaw, 'list'),
    issues: parseJson<SmIssue[]>(issuesRaw, 'check'),
  };
}

/** Deterministic issues from the last scan (`sm check --json`). */
export async function readIssues(workspaceRoot: string): Promise<SmIssue[]> {
  const root = assertWorkspaceRoot(workspaceRoot);
  const status = smStatus(root);
  if (status.state !== 'ready') throw new Error(status.guidance);
  return parseJson<SmIssue[]>(await smExec(status.binary, ['check', '--json'], root), 'check');
}

/** Mermaid rendering of the map for chat display (`sm graph`). */
export async function readMermaid(workspaceRoot: string): Promise<string> {
  const root = assertWorkspaceRoot(workspaceRoot);
  const status = smStatus(root);
  if (status.state !== 'ready') throw new Error(status.guidance);
  return smExec(status.binary, ['graph', '--format', 'mermaid'], root);
}
