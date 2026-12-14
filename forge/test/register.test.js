import { test } from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import TestRenderer, { act } from 'react-test-renderer';
import { importBundled } from './support/bundle.js';
import { registerSummary, sortRegisterRows } from '../src/frontend/components/model.js';

globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const { Register } = await importBundled('src/frontend/register.jsx');
const textOf = (n) => (n == null ? '' : typeof n === 'string' ? n : Array.isArray(n) ? n.map(textOf).join(' ') : textOf(n.children));

const jira = {
  ok: true, jql: 'aiActRisk IS NOT EMPTY ORDER BY aiActNextDeadline ASC, updated DESC', total: 2, counts: { 'HIGH-RISK': 1, MINIMAL: 1 },
  issues: [
    { key: 'AI-2', summary: 'Spam filter', riskLabel: 'MINIMAL', role: 'deployer', nextDeadline: null, classifiedOn: '2026-12-13' },
    { key: 'AI-1', summary: 'CV ranking', riskLabel: 'HIGH-RISK', role: 'deployer', nextDeadline: '2027-12-02', classifiedOn: '2026-12-14' },
  ],
};
const confluence = { ok: true, cql: 'type = page AND label IN ("aiact-transparency")', total: 1, counts: { TRANSPARENCY: 1 },
  pages: [{ id: '11', title: 'Support chatbot design', url: '/wiki/spaces/CS/pages/11', riskLabel: 'TRANSPARENCY', role: 'provider' }] };

test('register totals combine both sources, most serious first, and skip a failed source', () => {
  const s = registerSummary(jira, confluence);
  assert.equal(s.total, 3);
  assert.deepEqual(s.levels.map((l) => l.label), ['HIGH-RISK', 'TRANSPARENCY', 'MINIMAL']);
  assert.equal(registerSummary(jira, { ok: false, error: 'x' }).total, 2);
  assert.deepEqual(sortRegisterRows(jira.issues).map((r) => r.key), ['AI-1', 'AI-2']);
});

async function render(answer) {
  const calls = [];
  globalThis.__invoke = async (key, payload) => { calls.push({ key, payload }); return answer(payload); };
  let r;
  await act(async () => { r = TestRenderer.create(React.createElement(Register)); });
  return { r, calls, text: () => textOf(r.toJSON()) };
}

test('the register lists work items and pages with links, totals and the queries to find them', async () => {
  const { r, text } = await render(() => ({ ok: true, jira, confluence }));
  const page = text();
  assert.match(page, /AI Act register/);
  const links = r.root.findAll((n) => n.type === 'Link').map((l) => l.props.href);
  assert.deepEqual(links, ['/browse/AI-1', '/browse/AI-2', '/wiki/spaces/CS/pages/11']);
  assert.match(page, /aiActRisk IS NOT EMPTY/);
  assert.match(page, /High-risk/);
  assert.match(page, /2 Dec 2027/);
  const tables = r.root.findAll((n) => n.type === 'DynamicTable');
  assert.deepEqual(tables.map((t) => t.props.caption), ['Jira work items', 'Confluence pages']);
});

test('filtering by risk asks the resolver for that level only', async () => {
  const { r, calls } = await render(() => ({ ok: true, jira, confluence }));
  const high = r.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'High-risk')[0];
  await act(async () => { high.props.onClick(); });
  assert.deepEqual(calls.at(-1), { key: 'registerList', payload: { riskLabel: 'HIGH-RISK' } });
});

test('a source that failed shows a warning while the other still lists its items; empty sources explain what to do', async () => {
  const { text } = await render(() => ({ ok: true, jira: { ok: true, jql: 'q', counts: {}, issues: [] }, confluence: { ok: false, error: 'Confluence is not installed on this site.' } }));
  assert.match(text(), /Confluence pages: not available/);
  assert.match(text(), /Confluence is not installed on this site/);
  assert.match(text(), /No work items checked yet/);
  assert.match(text(), /Save to work item/);
});
