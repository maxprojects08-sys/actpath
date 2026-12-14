import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { parse } from 'yaml';
import * as handlers from '../src/rovo/whatif.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const manifest = parse(readFileSync(join(root, 'manifest.yml'), 'utf8'));
const modules = manifest.modules;
const actions = new Map(modules.action.map((a) => [a.key, a]));
const functions = new Map(modules.function.map((f) => [f.key, f]));
const KEY = /^[a-zA-Z0-9_-]+$/;

test('manifest parses and keys follow the Forge pattern', () => {
  for (const list of Object.values(modules)) for (const m of list) assert.match(m.key, KEY, m.key);
  const keys = Object.values(modules).flat().map((m) => m.key);
  assert.equal(new Set(keys).size, keys.length, 'module keys are unique');
});

test('every action points to a function whose handler is exported from src', async () => {
  const index = readFileSync(join(root, 'src/index.js'), 'utf8');
  for (const action of actions.values()) {
    const fn = functions.get(action.function);
    assert.ok(fn, `function ${action.function} for ${action.key}`);
    const [file, name] = fn.handler.split('.');
    assert.equal(file, 'index');
    assert.match(index, new RegExp(`export (async function|const) ${name}\\b|export \\{[^}]*\\b${name}\\b[^}]*\\}`), `${name} exported`);
    assert.ok(['GET', 'CREATE', 'UPDATE', 'DELETE', 'TRIGGER'].includes(action.actionVerb));
    assert.ok(action.description && action.description.length > 40, `${action.key} has a useful description`);
    for (const [name, input] of Object.entries(action.inputs ?? {})) {
      assert.ok(['string', 'integer', 'number', 'boolean'].includes(input.type), `${action.key}.${name} type`);
      assert.equal(typeof input.required, 'boolean', `${action.key}.${name} required`);
      assert.ok(input.title && input.description, `${action.key}.${name} title and description`);
    }
  }
  assert.equal(typeof handlers.makeCompareWhatIf, 'function');
});

test('rovo:agent fits the module limits and uses only declared actions', () => {
  assert.equal(modules['rovo:agent'].length, 1);
  const agent = modules['rovo:agent'][0];
  assert.ok(agent.name.length <= 30, 'agent name ≤ 30 characters');
  for (const key of agent.actions) assert.ok(actions.has(key), key);
  assert.ok(agent.actions.includes('compare-what-if'));
  const [, resource, path] = agent.prompt.match(/^resource:([^;]+);(.+)$/);
  const declared = manifest.resources.find((r) => r.key === resource);
  assert.ok(declared, 'prompt resource declared');
  assert.ok(existsSync(join(root, declared.path, path)), 'prompt file exists');
});

test('rovo:mcp fits the module limits and has the app.rovo metadata', () => {
  assert.equal(modules['rovo:mcp'].length, 1, 'at most one rovo:mcp module');
  const mcp = modules['rovo:mcp'][0];
  assert.ok(mcp.name.length <= 30);
  assert.ok(mcp.tools.length <= 50);
  for (const key of mcp.tools) {
    assert.ok(actions.has(key), key);
    assert.ok(key.length < 64);
  }
  // app.rovo becomes required with rovo:mcp from 5 January 2027, but the Forge CLI 16.1.0 schema still rejects it,
  // so it is added once the CLI accepts it. When present it must fit the documented limits.
  const rovo = manifest.app.rovo;
  if (!rovo) return;
  assert.ok(rovo.tag.length <= 8);
  assert.ok(rovo.description.length <= 100);
  assert.ok(rovo.keywords.join('').length <= 50);
});

test('the only writing action is the explicit save', () => {
  const writers = [...actions.values()].filter((a) => a.actionVerb !== 'GET').map((a) => a.key);
  assert.deepEqual(writers.sort(), ['publish-finding-to-graph', 'save-classification-to-issue']);
});

test('external fetch is limited to the ActPath API', () => {
  const backend = manifest.permissions.external.fetch.backend.map((entry) => (typeof entry === 'string' ? entry : entry.address));
  assert.deepEqual(backend, ['https://actpath-eu.vercel.app']);
});

test('manifest passes the Forge CLI schema and validators offline', async () => {
  // Same validator as `forge lint`/`forge deploy` (pinned with the CLI), without needing a login or a registered app.
  const { validate } = await import('@forge/manifest');
  const result = await validate(false, join(root, 'manifest.yml'));
  const messages = (result.errors ?? []).map((e) => e.message);
  assert.equal(result.success, true, messages.join('\n'));
});

// Marketplace review asks why each scope is needed. Every scope must map to code that uses it.
test('every requested scope is used by the app code', async () => {
  const { readdirSync, statSync } = await import('node:fs');
  const files = [];
  const walk = (dir) => readdirSync(dir).forEach((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) walk(path); else if (/\.jsx?$/.test(name)) files.push(path);
  });
  walk(join(root, 'src'));
  const code = files.map((f) => readFileSync(f, 'utf8')).join('\n');
  const evidence = {
    'read:jira-work': /\/rest\/api\/3\/(issue|search)/,
    'write:jira-work': /\/rest\/api\/3\/issue\/[^'"`]*\/(properties|comment)/,
    'read:page:confluence': /\/wiki\/api\/v2\/pages/,
    'write:page:confluence': /\/wiki\/api\/v2\/pages\/[^'"`]*\/properties|method: 'PUT'|method: 'POST'/,
    'read:label:confluence': /labels/,
    'write:label:confluence': /\/label/,
    'storage:app': /@forge\/kvs|storage\./,
  };
  for (const scope of manifest.permissions.scopes) {
    if (scope.includes(':graph:') || scope.endsWith(':object:jira')) {
      assert.ok(code.includes(`'${scope}'`), `${scope} is not listed in the Teamwork Graph code`);
      continue;
    }
    assert.ok(evidence[scope], `${scope} has no recorded reason; add one here or drop the scope`);
    assert.match(code, evidence[scope], `${scope} is requested but no code uses it`);
  }
});

test('write actions are explicit verbs and every agent action is also an MCP tool', () => {
  for (const action of actions.values()) {
    if (/save|publish/.test(action.key)) assert.notEqual(action.actionVerb, 'GET', action.key);
  }
  const agent = modules['rovo:agent'][0].actions;
  const tools = modules['rovo:mcp'][0].tools;
  assert.deepEqual([...agent].sort(), [...tools].sort());
});
