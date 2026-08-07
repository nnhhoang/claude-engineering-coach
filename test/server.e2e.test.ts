import { describe, it, expect, beforeAll } from 'vitest';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

const SERVER = fileURLToPath(new URL('../mcp/dist/server.mjs', import.meta.url));

async function connect() {
  const fakeHome = mkdtempSync(join(tmpdir(), 'coach-home-'));
  const transport = new StdioClientTransport({
    command: process.execPath,            // node
    args: [SERVER],
    env: { ...process.env, HOME: fakeHome, COACH_LOG_DIRS: '' },
  });
  const client = new Client({ name: 'test', version: '0.0.0' }, { capabilities: {} });
  await client.connect(transport);
  return { client, transport };
}

describe('coach MCP server (e2e, empty HOME)', () => {
  let client: Client;
  beforeAll(async () => { ({ client } = await connect()); });

  it('lists 18 tools including coach_summary, coach_map, coach_trust and coach_reload', async () => {
    const { tools } = await client.listTools();
    const names = tools.map(t => t.name);
    expect(names).toContain('coach_summary');
    expect(names).toContain('coach_map');
    expect(names).toContain('coach_skillRoi');
    expect(names).toContain('coach_harnessHealth');
    expect(names).toContain('coach_trust');
    expect(names).toContain('coach_reload');
    expect(names.length).toBe(18);
  });

  it('coach_summary returns text content that parses as JSON', async () => {
    const res: any = await client.callTool({ name: 'coach_summary', arguments: {} });
    const part = res.content[0];
    expect(part.type).toBe('text');
    expect(() => JSON.parse(part.text)).not.toThrow();
  });

  it('unknown tool reports an error result', async () => {
    const res: any = await client.callTool({ name: 'coach_bogus', arguments: {} });
    expect(res.isError).toBe(true);
  });
});
