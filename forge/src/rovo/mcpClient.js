// Minimal MCP client over Streamable HTTP (JSON-RPC 2.0), used by scripts/mcp-demo.mjs to call the
// ActPath tools that Forge exposes at https://mcp.atlassian.com/forge/<appId>. Not bundled into the app.
// The bearer token is only ever sent in the Authorization header; it is never logged or returned.

export const PROTOCOL_VERSION = '2025-06-18';
const APP_ID = /ari:cloud:ecosystem::app\/([0-9a-f-]{36})/i;

/** The Forge MCP endpoint for an app id or full ARI from the manifest. */
export function mcpUrl(appId) {
  const match = String(appId ?? '').match(APP_ID);
  const uuid = match ? match[1] : String(appId ?? '').trim();
  if (!/^[0-9a-f-]{36}$/i.test(uuid)) throw new Error(`"${appId}" is not a Forge app id.`);
  if (/^0{8}-/.test(uuid)) throw new Error('The manifest still has the placeholder app id. Run `forge register` first.');
  return `https://mcp.atlassian.com/forge/${uuid}`;
}

/** Read JSON-RPC messages from a JSON body or a text/event-stream body. */
export function parseMessages(contentType, body) {
  if (!body || !body.trim()) return [];
  if (String(contentType).includes('text/event-stream')) {
    const messages = [];
    for (const event of body.split(/\r?\n\r?\n/)) {
      const data = event.split(/\r?\n/).filter((l) => l.startsWith('data:')).map((l) => l.slice(5).replace(/^ /, '')).join('\n');
      if (data) messages.push(JSON.parse(data));
    }
    return messages;
  }
  const parsed = JSON.parse(body);
  return Array.isArray(parsed) ? parsed : [parsed];
}

export class McpError extends Error {
  constructor(message, { status, code } = {}) {
    super(message);
    this.name = 'McpError';
    this.status = status;
    this.code = code;
  }
}

export function createMcpClient({ url, token, fetchImpl = globalThis.fetch, clientName = 'actpath-mcp-demo' }) {
  let nextId = 1;
  let sessionId = null;

  async function post(message) {
    const headers = {
      'Content-Type': 'application/json',
      Accept: 'application/json, text/event-stream',
      'MCP-Protocol-Version': PROTOCOL_VERSION,
    };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (sessionId) headers['Mcp-Session-Id'] = sessionId;
    const response = await fetchImpl(url, { method: 'POST', headers, body: JSON.stringify(message) });
    const newSession = response.headers?.get?.('mcp-session-id');
    if (newSession) sessionId = newSession;
    const text = await response.text();
    if (response.status === 401) {
      throw new McpError('The MCP server needs a valid sign-in (HTTP 401). Get a token with an MCP client such as Claude Code or MCP Inspector, or check that the token has not expired.', { status: 401 });
    }
    if (response.status === 403) {
      throw new McpError('Access denied (HTTP 403). Ask a site admin to enable ActPath\'s tools under Connected apps → Tools.', { status: 403 });
    }
    if (!response.ok && response.status !== 202) {
      throw new McpError(`MCP server returned HTTP ${response.status}: ${text.slice(0, 300)}`, { status: response.status });
    }
    return parseMessages(response.headers?.get?.('content-type') ?? '', text);
  }

  async function request(method, params) {
    const id = nextId++;
    const messages = await post({ jsonrpc: '2.0', id, method, params });
    const reply = messages.find((m) => m.id === id);
    if (!reply) throw new McpError(`No reply to ${method}.`);
    if (reply.error) throw new McpError(`${method} failed: ${reply.error.message}`, { code: reply.error.code });
    return reply.result;
  }

  return {
    get sessionId() { return sessionId; },
    async initialize() {
      const result = await request('initialize', {
        protocolVersion: PROTOCOL_VERSION,
        capabilities: {},
        clientInfo: { name: clientName, version: '1.0.0' },
      });
      await post({ jsonrpc: '2.0', method: 'notifications/initialized' });
      return result;
    },
    async listTools() {
      const tools = [];
      let cursor;
      do {
        const page = await request('tools/list', cursor ? { cursor } : {});
        tools.push(...(page.tools ?? []));
        cursor = page.nextCursor;
      } while (cursor);
      return tools;
    },
    async callTool(name, args) {
      const result = await request('tools/call', { name, arguments: args });
      return { ...result, data: toolData(result) };
    },
  };
}

/** The tool's JSON answer: structuredContent when present, otherwise the first text block parsed as JSON. */
export function toolData(result) {
  if (result?.structuredContent) return result.structuredContent;
  const text = (result?.content ?? []).find((c) => c.type === 'text')?.text;
  if (text === undefined) return null;
  try { return JSON.parse(text); } catch { return text; }
}

/** Find a tool by its action key; Forge may prefix or suffix tool names. */
export function findTool(tools, actionKey) {
  return tools.find((t) => t.name === actionKey) ?? tools.find((t) => t.name.endsWith(actionKey) || t.name.includes(actionKey));
}
