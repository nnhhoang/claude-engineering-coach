// Keep this first: installs the fail-closed rule trust gate before any import
// chain reaches core/detector-registry's loadPersonalRules() side effect.
import './trust-init.js';
import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { TOOL_DEFS, runTool } from './tool-defs.js';
import { getAnalyzer, reloadAnalyzer } from './analyzer-cache.js';

const RELOAD_TOOL = {
  name: 'coach_reload',
  description: 'Re-read local AI session logs from disk (use after new coding sessions).',
  inputSchema: { type: 'object', properties: {} },
};

const ALL_TOOLS = [...TOOL_DEFS, RELOAD_TOOL];

const server = new Server(
  { name: 'coach', version: '0.1.0' },
  { capabilities: { tools: {} } },
);

server.setRequestHandler(ListToolsRequestSchema, async () => ({ tools: ALL_TOOLS }));

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;
  const input = (args ?? {}) as Record<string, unknown>;
  try {
    if (name === 'coach_reload') {
      reloadAnalyzer();
      getAnalyzer(); // warm the cache
      return { content: [{ type: 'text', text: 'Reloaded session logs.' }] };
    }
    const text = await runTool(getAnalyzer(), name, input);
    return { content: [{ type: 'text', text }] };
  } catch (err) {
    return {
      content: [{ type: 'text', text: `Coach error: ${(err as Error).message}` }],
      isError: true,
    };
  }
});

async function main(): Promise<void> {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  // Never log to stdout (reserved for the protocol); stderr is fine.
  console.error('coach MCP server ready on stdio');
}

main().catch((err) => {
  console.error('coach MCP server failed to start:', err);
  process.exit(1);
});
