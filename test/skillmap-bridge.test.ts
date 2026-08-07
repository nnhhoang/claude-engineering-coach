import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { mkdtempSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { resolveSmBinary, resetBinaryCache, smStatus, hasSkillMapDir } from '../mcp/skillmap-bridge';

/**
 * Bridge behavior that must hold WITHOUT the real sm binary: resolution
 * order, fail-safe guidance when missing, and the read-only refusal for
 * uninitialized projects. The real-binary path is covered by
 * test/skillmap.e2e.test.ts.
 */

const savedEnv = { bin: process.env.SKILL_MAP_BIN, path: process.env.PATH };

beforeEach(() => resetBinaryCache());
afterEach(() => {
  process.env.SKILL_MAP_BIN = savedEnv.bin;
  if (savedEnv.bin === undefined) delete process.env.SKILL_MAP_BIN;
  process.env.PATH = savedEnv.path;
  resetBinaryCache();
});

function tempWorkspace(): string {
  return mkdtempSync(join(tmpdir(), 'smb-ws-'));
}

/** A workspace whose node_modules/.bin contains a fake executable sm. */
function workspaceWithLocalSm(): { root: string; sm: string } {
  const root = tempWorkspace();
  const bin = join(root, 'node_modules', '.bin');
  mkdirSync(bin, { recursive: true });
  const sm = join(bin, 'sm');
  writeFileSync(sm, '#!/bin/sh\necho fake-sm\n', { mode: 0o755 });
  return { root, sm };
}

describe('resolveSmBinary', () => {
  it('SKILL_MAP_BIN env override wins over everything', () => {
    const { root, sm } = workspaceWithLocalSm();
    process.env.SKILL_MAP_BIN = sm;
    expect(resolveSmBinary(root)).toBe(sm);
  });

  it('falls back to the workspace-local node_modules/.bin', () => {
    delete process.env.SKILL_MAP_BIN;
    process.env.PATH = '/nonexistent'; // hide any global sm
    const { root, sm } = workspaceWithLocalSm();
    expect(resolveSmBinary(root)).toBe(sm);
  });

  it('returns null when nothing is available', () => {
    delete process.env.SKILL_MAP_BIN;
    process.env.PATH = '/nonexistent';
    expect(resolveSmBinary(tempWorkspace())).toBeNull();
  });

  it('a dangling SKILL_MAP_BIN is skipped, not trusted', () => {
    delete process.env.SKILL_MAP_BIN;
    process.env.PATH = '/nonexistent';
    process.env.SKILL_MAP_BIN = '/nope/sm';
    const { root, sm } = workspaceWithLocalSm();
    expect(resolveSmBinary(root)).toBe(sm);
  });
});

describe('smStatus', () => {
  it('reports no-binary with install guidance', () => {
    delete process.env.SKILL_MAP_BIN;
    process.env.PATH = '/nonexistent';
    const status = smStatus(tempWorkspace());
    expect(status.state).toBe('no-binary');
    expect((status as { guidance: string }).guidance).toContain('@skill-map/cli');
  });

  it('reports not-initialized for a workspace without .skill-map', () => {
    const { root, sm } = workspaceWithLocalSm();
    process.env.SKILL_MAP_BIN = sm;
    const status = smStatus(root);
    expect(status.state).toBe('not-initialized');
    expect((status as { guidance: string }).guidance).toContain('sm init');
  });

  it('throws on a workspaceRoot that is not a directory', () => {
    expect(() => smStatus('/definitely/not/a/dir')).toThrow(/not a directory/);
  });

  it('hasSkillMapDir flips once .skill-map exists', () => {
    const root = tempWorkspace();
    expect(hasSkillMapDir(root)).toBe(false);
    mkdirSync(join(root, '.skill-map'));
    expect(hasSkillMapDir(root)).toBe(true);
  });
});
