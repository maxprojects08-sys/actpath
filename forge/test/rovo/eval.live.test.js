// The 15-conversation evaluation set (eval/conversations.json), played turn by turn through the real action
// handlers against a real ActPath API. Skipped unless ACTPATH_LIVE_URL is set, e.g.
//   uvicorn api.index:app --port 8765 &  ACTPATH_LIVE_URL=http://localhost:8765 npm test
import { test, mock } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const base = process.env.ACTPATH_LIVE_URL;
const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const { conversations } = JSON.parse(readFileSync(join(root, 'eval/conversations.json'), 'utf8'));

mock.module('@forge/api', {
  defaultExport: { asUser: () => ({}) },
  namedExports: {
    route: (s, ...v) => s.reduce((o, p, i) => o + p + (i < v.length ? v[i] : ''), ''),
    // Send the app's classify calls to the API under test instead of production.
    fetch: (url, init) => fetch(String(url).replace('https://actpath-eu.vercel.app', base), init),
  },
});
class FakeResolver { define() {} getDefinitions() { return {}; } }
mock.module('@forge/resolver', { defaultExport: FakeResolver });
const handlers = base ? await import('../../src/index.js') : {};
const TOOLS = { 'classify-ai-system': 'classifyAiSystem', 'compare-what-if': 'compareWhatIf' };

const ids = (out) => out.dutyIds ?? (out.duties ?? []).map((d) => d.id);

function check(out, expect, where) {
  const say = (msg) => `${where}: ${msg}\n${JSON.stringify(out).slice(0, 600)}`;
  assert.equal(out.status, expect.status, say(`status ${out.status}${out.error ? ` (${out.error})` : ''}`));
  if (expect.question) assert.equal(out.question?.id, expect.question, say('question'));
  if (expect.verdict) assert.equal(out.verdict?.label, expect.verdict, say('verdict'));
  if (expect.role) assert.equal(out.system?.role, expect.role, say('role'));
  if (expect.points) assert.deepEqual((out.system?.annex_iii_points ?? []).map((p) => p.point_code).sort(), [...expect.points].sort(), say('Annex III points'));
  for (const id of expect.duties ?? []) assert.ok(ids(out).includes(id), say(`missing duty ${id}`));
  if (expect.maxDuties !== undefined) assert.ok(out.dutyCount <= expect.maxDuties, say('too many duties'));
  for (const article of expect.articles ?? []) assert.ok(out.duties.some((d) => d.article === article && d.url?.startsWith('https://eur-lex.europa.eu/')), say(`article ${article} with EUR-Lex link`));
  for (const id of expect.inForce ?? []) assert.equal(out.duties.find((d) => d.id === id)?.inForce, true, say(`${id} in force`));
  for (const id of expect.notInForce ?? []) assert.equal(out.duties.find((d) => d.id === id)?.inForce, false, say(`${id} not yet in force`));
  if ('verdictChanged' in expect) assert.equal(out.verdictChanged, expect.verdictChanged, say(`verdictChanged (${out.headline})`));
  if (expect.after) assert.equal(out.after?.label, expect.after, say('verdict after'));
  for (const id of expect.added ?? []) assert.ok(out.dutiesAdded.some((d) => d.id === id), say(`not added: ${id}`));
  for (const id of expect.removed ?? []) assert.ok(out.dutiesRemoved.some((d) => d.id === id), say(`not removed: ${id}`));
  if (out.status === 'classified' || out.status === 'compared') assert.match(out.disclaimer, /not legal advice/);
  if (out.status === 'compared') assert.equal(out.complete, true, say('what-if compared every duty'));
}

test('the evaluation set has 15 conversations with unique ids', () => {
  assert.equal(conversations.length, 15);
  assert.equal(new Set(conversations.map((c) => c.id)).size, 15);
});

for (const conversation of conversations) {
  test(`conversation: ${conversation.id} (${conversation.theme})`, { skip: !base }, async () => {
    let last = null;
    let answersJson;
    let lastTool = 'classify-ai-system';
    let lastInput = {};
    for (const [i, turn] of conversation.turns.entries()) {
      const where = `${conversation.id} turn ${i + 1}`;
      let tool = turn.tool ?? lastTool;
      let input;
      if (turn.choose) {
        // The user picks an option by its label; the agent sends that option's answersJson unchanged.
        const option = last?.question?.options?.find((o) => new RegExp(turn.choose, 'i').test(o.label));
        assert.ok(option, `${where}: no option matching /${turn.choose}/ in ${JSON.stringify(last?.question?.options?.map((o) => o.label))}`);
        input = { ...lastInput, answersJson: option.answersJson };
        tool = lastTool;
      } else {
        input = { description: conversation.description, ...(answersJson ? { answersJson } : {}), ...(turn.input ?? {}) };
        if (turn.change) input.change = JSON.stringify(turn.change);
      }
      last = await handlers[TOOLS[tool]](input);
      check(last, turn.expect, where);
      if (last.answersJson) answersJson = last.answersJson;
      if (tool === 'classify-ai-system') lastInput = { ...input };
      lastTool = tool;
    }
  });
}
