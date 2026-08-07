import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * The plugin manifest surface (.mcp.json, commands/) is what Claude Code
 * actually loads — a malformed entry fails silently at plugin-install time,
 * far from any stack trace. These tests are the loud version.
 */

const root = fileURLToPath(new URL('..', import.meta.url));

type ServerDef = { command: string; args: string[] };

const readServers = (): Record<string, ServerDef> =>
  JSON.parse(readFileSync(join(root, '.mcp.json'), 'utf8')).mcpServers;

describe('.mcp.json', () => {
  it('parses and every server is well-formed', () => {
    const servers = readServers();
    expect(Object.keys(servers).length).toBeGreaterThan(0);
    for (const [name, def] of Object.entries(servers)) {
      expect(typeof def.command, `${name}.command`).toBe('string');
      expect(def.command.length, `${name}.command`).toBeGreaterThan(0);
      expect(Array.isArray(def.args), `${name}.args`).toBe(true);
      for (const arg of def.args) expect(typeof arg).toBe('string');
    }
  });

  it('registers the coach server from the plugin root', () => {
    const servers = readServers();
    expect(servers.coach.args.join(' ')).toContain('${CLAUDE_PLUGIN_ROOT}');
  });

  it('registers the agentmemory server', () => {
    const servers = readServers();
    expect(servers.agentmemory.command).toBe('npx');
    expect(servers.agentmemory.args).toContain('@agentmemory/mcp');
  });
});

describe('hooks/hooks.json', () => {
  it('parses, and every hook entry is a well-formed command hook', () => {
    const cfg = JSON.parse(readFileSync(join(root, 'hooks', 'hooks.json'), 'utf8'));
    const groups = cfg.hooks.PreToolUse;
    expect(Array.isArray(groups)).toBe(true);
    for (const group of groups) {
      expect(typeof group.matcher).toBe('string');
      for (const hook of group.hooks) {
        expect(hook.type).toBe('command');
        expect(typeof hook.command).toBe('string');
        expect(hook.command.length).toBeGreaterThan(0);
      }
    }
  });

  it('the rtk hook passes through when rtk is not installed', () => {
    const cfg = JSON.parse(readFileSync(join(root, 'hooks', 'hooks.json'), 'utf8'));
    const rtkHook = cfg.hooks.PreToolUse.flatMap((g: { hooks: { command: string }[] }) => g.hooks)
      .find((h: { command: string }) => h.command.includes('rtk'));
    expect(rtkHook).toBeDefined();
    // fail-open guard: absence of rtk must mean "allow unchanged", never "block Bash"
    expect(rtkHook.command).toContain('command -v rtk');
    expect(rtkHook.command).toContain('exit 0');
  });
});

describe('commands/', () => {
  it('every command carries frontmatter with a description', () => {
    const files = readdirSync(join(root, 'commands')).filter((f) => f.endsWith('.md'));
    expect(files.length).toBeGreaterThanOrEqual(5);
    for (const f of files) {
      const text = readFileSync(join(root, 'commands', f), 'utf8');
      expect(text.startsWith('---\n'), `${f} frontmatter`).toBe(true);
      expect(text, `${f} description`).toMatch(/\ndescription:\s*\S/);
    }
  });
});

describe('skills/', () => {
  it('every vendored skill has SKILL.md frontmatter with name and description', () => {
    const skills = readdirSync(join(root, 'skills'), { withFileTypes: true })
      .filter((d) => d.isDirectory())
      .map((d) => d.name);
    expect(skills).toContain('architecture-diagram-creator');
    for (const s of skills) {
      const text = readFileSync(join(root, 'skills', s, 'SKILL.md'), 'utf8');
      expect(text.startsWith('---\n'), `${s} frontmatter`).toBe(true);
      expect(text, `${s} name`).toMatch(/\nname:\s*\S/);
      expect(text, `${s} description`).toMatch(/\ndescription:\s*\S/);
    }
  });

  it('vendored skills are pinned in VENDOR.md', () => {
    const vendor = readFileSync(join(root, 'VENDOR.md'), 'utf8');
    expect(vendor).toContain('skills/architecture-diagram-creator/');
    expect(vendor).toMatch(/71429f72e5c298a354e71cfe1d3cb2722b20d4f9/);
  });
});
