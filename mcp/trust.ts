/**
 * Fail-closed trust gate for the MCP server.
 *
 * The vendored core supports trust-on-first-use for personal rule files
 * (core/rule-trust.ts), but the gate is opt-in: when no gate is installed the
 * loaders admit everything. Upstream wires the gate to VS Code `globalState`
 * plus an approval webview; an MCP stdio server has neither, so this module
 * supplies the missing pieces:
 *
 *   - a file-backed Memento (`~/.ai-engineer-coach/trust.json`, mode 0600)
 *     recording SHA-256 approvals per absolute file path
 *   - `installTrustGate()`: installs that store as the loaders' default gate,
 *     so every personal rule file is BLOCKED until explicitly approved
 *   - status / approve / revoke actions, surfaced by the `coach_trust` tool
 *
 * Consent model: `status` lists each pending file with its path, layer, kind,
 * sha256 and a content preview for the user to review in-chat. `approve`
 * requires echoing the exact sha256 from that listing, tying consent to the
 * reviewed content. Editing an approved file invalidates the approval (the
 * content hash no longer matches), returning it to pending.
 *
 * Threat model: rule files sourced from outside the user -- a cloned repo's
 * `.ai-engineer-coach/` directory, a pasted "rule pack". An attacker who can
 * already write `~/.ai-engineer-coach/trust.json` can equally edit
 * `~/.zshenv`; defending the home directory against its own user is out of
 * scope, exactly as it is for upstream's globalState store.
 */

import * as fs from 'node:fs';
import * as path from 'node:path';
import * as os from 'node:os';
import {
  createTrustGate,
  canonicalApprovalKey,
  listApproved,
  approve,
  revoke,
  getPending,
  clearPending,
  type TrustMemento,
} from '../core/rule-trust';
import {
  setDefaultTrustGate,
  loadPersonalRules,
  getPersonalRulesDir,
} from '../core/rule-loader';
import { clearLayerRules } from '../core/rule-engine';

const TRUST_FILE = (): string =>
  path.join(os.homedir(), '.ai-engineer-coach', 'trust.json');

/**
 * Minimal file-backed `vscode.Memento` replacement. Reads lazily once; any
 * read/parse failure yields an empty map, i.e. nothing is approved (fail
 * closed). Writes are synchronous with owner-only permissions.
 */
class FileMemento implements TrustMemento {
  private data: Record<string, unknown> | null = null;

  private load(): Record<string, unknown> {
    if (this.data) return this.data;
    try {
      this.data = JSON.parse(fs.readFileSync(TRUST_FILE(), 'utf-8')) as Record<string, unknown>;
    } catch {
      this.data = {};
    }
    return this.data;
  }

  get<T>(key: string, defaultValue: T): T {
    const value = this.load()[key];
    return value === undefined ? defaultValue : (value as T);
  }

  update(key: string, value: unknown): Promise<void> {
    const data = this.load();
    data[key] = value;
    const file = TRUST_FILE();
    fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
    fs.writeFileSync(file, JSON.stringify(data, null, 2), { encoding: 'utf-8', mode: 0o600 });
    return Promise.resolve();
  }
}

let store: FileMemento | undefined;
function getStore(): FileMemento {
  if (!store) store = new FileMemento();
  return store;
}

/**
 * Install the fail-closed gate as the loaders' default. MUST run before any
 * module that transitively imports core/detector-registry, whose module-load
 * side effect calls `loadPersonalRules()` -- see mcp/trust-init.ts.
 */
export function installTrustGate(): void {
  setDefaultTrustGate(createTrustGate(getStore()));
}

/** Preview length for pending files -- enough to review a rule in-chat. */
const PREVIEW_CHARS = 600;

export interface TrustStatus {
  personalRulesDir: string;
  activePersonalRules: number;
  approved: Array<{ path: string; sha256: string; approvedAt: string }>;
  pending: Array<{ path: string; layer: string; kind: string; sha256: string; preview: string }>;
}

/**
 * Drop and re-load the personal layer through the gate, so the registry and
 * pending list always reflect the current approval state and file contents.
 */
function refreshPersonalLayer(): number {
  clearLayerRules('personal');
  clearPending();
  return loadPersonalRules();
}

export function trustStatus(): TrustStatus {
  const active = refreshPersonalLayer();
  return {
    personalRulesDir: getPersonalRulesDir(),
    activePersonalRules: active,
    approved: Object.entries(listApproved(getStore())).map(([p, entry]) => ({
      path: p,
      sha256: entry.hash,
      approvedAt: new Date(entry.approvedAt).toISOString(),
    })),
    pending: getPending().map(e => ({
      path: e.filePath,
      layer: e.layer,
      kind: e.kind,
      sha256: e.hash,
      preview: e.content.slice(0, PREVIEW_CHARS),
    })),
  };
}

export async function trustApprove(filePath: string, sha256: string): Promise<TrustStatus> {
  if (!filePath || !sha256) {
    throw new Error('approve requires both "path" and "sha256" (copy them from a coach_trust status call).');
  }
  refreshPersonalLayer();
  const key = canonicalApprovalKey(filePath);
  const entry = getPending().find(e => canonicalApprovalKey(e.filePath) === key);
  if (!entry) {
    throw new Error(`No pending file at ${filePath}. Run coach_trust with action "status" to list pending files.`);
  }
  if (entry.hash.toLowerCase() !== sha256.trim().toLowerCase()) {
    throw new Error(
      `sha256 mismatch for ${filePath}: the file's current hash is ${entry.hash}. ` +
      'Re-run status, have the user review the current content, and approve that hash.',
    );
  }
  await approve(getStore(), entry.filePath, entry.content);
  return trustStatus();
}

export async function trustRevoke(filePath: string): Promise<TrustStatus> {
  if (!filePath) throw new Error('revoke requires "path".');
  await revoke(getStore(), filePath);
  return trustStatus();
}
