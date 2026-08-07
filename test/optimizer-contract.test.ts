import { describe, it, expect } from 'vitest';
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * The optimizer is Python; this project's gate is vitest. These tests pin the
 * cross-language contract — the facts each side assumes about the other — so a
 * change on one side that breaks the other fails `npm test` rather than
 * surfacing during someone's live, billable run.
 */

const root = fileURLToPath(new URL('..', import.meta.url));
const readJson = (...parts: string[]) =>
  JSON.parse(readFileSync(join(root, ...parts), 'utf8'));

type Target = { component: string; path: string; description?: string };

describe('optimizer/targets.json', () => {
  it('is version 1 and declares at least one target', () => {
    const targets = readJson('optimizer', 'targets.json');
    expect(targets.version).toBe(1);
    expect(Array.isArray(targets.targets)).toBe(true);
    expect(targets.targets.length).toBeGreaterThan(0);
  });

  it('every optimizable prompt exists and has frontmatter with a description', () => {
    // The optimizer rewrites only the body and re-attaches this frontmatter
    // verbatim; a target without it would have nothing to preserve.
    const { targets } = readJson('optimizer', 'targets.json') as { targets: Target[] };
    for (const target of targets) {
      const full = join(root, target.path);
      expect(existsSync(full), `${target.path} is declared but missing`).toBe(true);
      const text = readFileSync(full, 'utf8');
      expect(text.startsWith('---\n'), `${target.path} frontmatter`).toBe(true);
      expect(text, `${target.path} description`).toMatch(/\ndescription:\s*\S/);
    }
  });

  it('targets stay inside commands/ and never point at the optimizer itself', () => {
    const { targets } = readJson('optimizer', 'targets.json') as { targets: Target[] };
    for (const target of targets) {
      expect(target.path.startsWith('commands/'), `${target.path} outside commands/`).toBe(true);
      expect(target.path).not.toContain('..');
      expect(target.path.startsWith('optimizer/')).toBe(false);
    }
  });

  it('component names are unique', () => {
    const { targets } = readJson('optimizer', 'targets.json') as { targets: Target[] };
    const names = targets.map((t) => t.component);
    expect(new Set(names).size).toBe(names.length);
  });
});

describe('optimizer task suite', () => {
  const suitePath = join(root, 'optimizer', 'tasks', 'coaching.jsonl');

  it('every task line parses and carries the required keys', () => {
    const lines = readFileSync(suitePath, 'utf8')
      .split('\n')
      .filter((line) => line.trim() && !line.trimStart().startsWith('//'));
    expect(lines.length).toBeGreaterThanOrEqual(10);
    for (const line of lines) {
      const task = JSON.parse(line);
      for (const key of ['id', 'component', 'request']) {
        expect(task[key], `task ${task.id ?? '?'} missing ${key}`).toBeTruthy();
      }
    }
  });

  it('every task targets a declared component', () => {
    const { targets } = readJson('optimizer', 'targets.json') as { targets: Target[] };
    const declared = new Set(targets.map((t) => t.component));
    const lines = readFileSync(suitePath, 'utf8')
      .split('\n')
      .filter((line) => line.trim() && !line.trimStart().startsWith('//'));
    for (const line of lines) {
      const task = JSON.parse(line);
      expect(declared.has(task.component), `${task.id} targets ${task.component}`).toBe(true);
    }
  });
});

describe('optimizer/context.json', () => {
  it('every provider declares a binary, an argv template and a probe', () => {
    const config = readJson('optimizer', 'context.json');
    const providers = Object.entries(config.providers) as [string, Record<string, unknown>][];
    expect(providers.length).toBeGreaterThan(0);
    for (const [name, provider] of providers) {
      expect(typeof provider.binary, `${name}.binary`).toBe('string');
      expect(Array.isArray(provider.argv), `${name}.argv`).toBe(true);
      expect(Array.isArray(provider.probe), `${name}.probe`).toBe(true);
    }
  });

  it('keeps a universally available provider last so retrieval always degrades', () => {
    const config = readJson('optimizer', 'context.json');
    const names = Object.keys(config.providers);
    expect(names[names.length - 1]).toBe('git-grep');
    expect(config.providers['git-grep'].enabled).not.toBe(false);
  });

  it('argv templates substitute the query rather than interpolating a shell string', () => {
    const config = readJson('optimizer', 'context.json');
    for (const [name, provider] of Object.entries(config.providers) as [string, any][]) {
      const argv = provider.argv as string[];
      expect(argv.some((part) => part.includes('{query}')), `${name} has no {query}`).toBe(true);
      for (const part of argv) {
        expect(part, `${name} argv part looks like shell`).not.toMatch(/[;&|`$()]/);
      }
    }
  });
});

describe('optimizer safety invariants', () => {
  it('run output and the venv are gitignored', () => {
    // `apply` refuses on a dirty tree; if run output were tracked, every run
    // would block the apply it exists to produce.
    const gitignore = readFileSync(join(root, '.gitignore'), 'utf8');
    for (const entry of ['optimizer/runs/', 'optimizer/.venv/']) {
      expect(gitignore, `${entry} must be ignored`).toContain(entry);
    }
  });

  it('the gepa dependency is pinned exactly', () => {
    const requirements = readFileSync(join(root, 'optimizer', 'requirements.txt'), 'utf8');
    expect(requirements).toMatch(/^gepa==\d+\.\d+\.\d+$/m);
  });

  it('the pinned version in code matches requirements.txt', () => {
    const requirements = readFileSync(join(root, 'optimizer', 'requirements.txt'), 'utf8');
    const pinned = requirements.match(/^gepa==(\d+\.\d+\.\d+)$/m)?.[1];
    const init = readFileSync(join(root, 'optimizer', 'coach_gepa', '__init__.py'), 'utf8');
    expect(init).toContain(`GEPA_PIN = "${pinned}"`);
  });

  it('the optimizer is not loaded by the plugin runtime', () => {
    // The strongest safety control is structural: this tool cannot run inside
    // a user's session because nothing in the shipped surface references it.
    const mcpConfig = readFileSync(join(root, '.mcp.json'), 'utf8');
    expect(mcpConfig).not.toContain('optimizer');
    expect(mcpConfig).not.toContain('coach_gepa');
    const pkg = readJson('package.json');
    expect(Object.keys(pkg.dependencies ?? {})).not.toContain('coach-gepa');
  });
});
