#!/usr/bin/env node
// Call ActPath's Forge MCP tools from outside Atlassian, as an external AI client would.
//
//   node scripts/mcp-demo.mjs --print-config          # endpoint and client setup for this app
//   MCP_ACCESS_TOKEN=... node scripts/mcp-demo.mjs    # list tools, classify a system, run a what-if
//   MCP_ACCESS_TOKEN=... node scripts/mcp-demo.mjs --issue AI-12 --change '{"human_final_decision": true}'
//
// The endpoint uses OAuth 2.1. The easiest way to sign in is an MCP client that does it for you
// (Claude Code: `claude mcp add --transport http actpath <url>` then `/mcp`; or
// `npx @modelcontextprotocol/inspector`). For this script, pass a bearer token in MCP_ACCESS_TOKEN;
// it is sent only in the Authorization header and never printed. Set MCP_URL to override the endpoint.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { parse } from 'yaml';
import { createMcpClient, findTool, mcpUrl } from '../src/rovo/mcpClient.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const flag = (name) => args.includes(name);
const option = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };

const DEMO = 'We use an AI tool that ranks job applicants and filters out CVs before a recruiter sees them.';

function endpoint() {
  if (process.env.MCP_URL) return process.env.MCP_URL;
  const manifest = parse(readFileSync(join(root, 'manifest.yml'), 'utf8'));
  return mcpUrl(manifest.app?.id);
}

function printConfig(url) {
  console.log(`ActPath MCP endpoint: ${url}

1. A site or org admin enables the tools: Atlassian Administration → Apps → Sites → Connected apps → ActPath → Tools.
2. Claude Code:
     claude mcp add --transport http actpath ${url}
     then run /mcp and sign in (choose the site, approve the scopes and tools).
3. Any MCP client config (.mcp.json):
${JSON.stringify({ mcpServers: { actpath: { type: 'http', url } } }, null, 2).replace(/^/gm, '     ')}
4. MCP Inspector:
     npx @modelcontextprotocol/inspector   (Transport: Streamable HTTP, URL above)`);
}

const show = (label, value) => console.log(`\n── ${label}\n${typeof value === 'string' ? value : JSON.stringify(value, null, 2)}`);

async function main() {
  const url = endpoint();
  if (flag('--print-config') || flag('-h') || flag('--help')) return printConfig(url);
  const token = process.env.MCP_ACCESS_TOKEN;
  if (!token) {
    printConfig(url);
    console.error('\nSet MCP_ACCESS_TOKEN to run the demo calls from this script.');
    process.exitCode = 2;
    return;
  }
  const client = createMcpClient({ url, token });
  const info = await client.initialize();
  show('Connected', `${info.serverInfo?.name ?? 'server'} ${info.serverInfo?.version ?? ''} (protocol ${info.protocolVersion})`);
  const tools = await client.listTools();
  show('Tools', tools.map((t) => `${t.name}: ${(t.description ?? '').split('. ')[0]}`).join('\n'));

  const issue = option('--issue');
  const classifyTool = findTool(tools, issue ? 'classify-jira-issue' : 'classify-ai-system');
  const whatIfTool = findTool(tools, 'compare-what-if');
  if (!classifyTool) throw new Error('The classify tool is not exposed. Check that the tools are enabled for this site.');
  const base = issue ? { issueKey: issue } : { description: option('--description') ?? DEMO, role: 'deployer' };

  let result = (await client.callTool(classifyTool.name, base)).data;
  let answers = {};
  if (result?.status === 'needs_input') {
    show('ActPath asks', `${result.question?.question}\nOptions: ${(result.question?.options ?? []).map((o) => o.label).join(' | ')}`);
    const first = result.question?.options?.[0];
    if (first) {
      console.log(`(demo picks "${first.label}")`);
      answers = first.facts ?? {};
      result = (await client.callTool(classifyTool.name, { ...base, answersJson: JSON.stringify(answers) })).data;
    }
  }
  show('Classification', result?.verdict
    ? `${result.verdict.label}: ${result.verdict.why}\n${(result.duties ?? []).map((d) => `• ${d.title} (${d.article}${d.appliesFrom ? `, from ${d.appliesFrom}` : ''})`).join('\n')}`
    : result);

  if (whatIfTool) {
    const change = option('--change') ?? '{"role": "provider"}';
    const call = { ...base, change, ...(Object.keys(answers).length ? { answersJson: JSON.stringify(answers) } : {}) };
    const diff = (await client.callTool(whatIfTool.name, call)).data;
    show(`What if ${change}`, diff?.headline
      ? `${diff.headline}\n+ ${(diff.dutiesAdded ?? []).map((d) => d.title).join('\n+ ') || 'nothing added'}\n- ${(diff.dutiesRemoved ?? []).map((d) => d.title).join('\n- ') || 'nothing removed'}`
      : diff);
  }
  console.log('\nLegal information, not legal advice.');
}

main().catch((error) => {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
});
