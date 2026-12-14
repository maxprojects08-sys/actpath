import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { checklistMarkdown, groupByDate, makeExportChecklist, shortTitle } from '../../src/rovo/checklist.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const fixture = (name) => JSON.parse(readFileSync(join(root, 'test/fixtures', `${name}.json`), 'utf8'));
const high = fixture('classified-high-risk');

test('groupByDate puts duties in force first, then by date, then undated', () => {
  const groups = groupByDate([
    { id: 'c', applies_from: '2027-12-02', in_force: false },
    { id: 'a', applies_from: '2025-02-02', in_force: true },
    { id: 'd', applies_from: null, in_force: false },
    { id: 'b', applies_from: '2026-08-02', in_force: false },
    { id: 'e', applies_from: '2027-12-02', in_force: false },
  ], { date: '2026-08-02', days: 10 });
  assert.deepEqual(groups.map((g) => g.duties.map((d) => d.id)), [['a'], ['b'], ['c', 'e'], ['d']]);
  assert.equal(groups[1].days, 10);
});

test('checklist lists every duty with a checkbox, article link and date heading', () => {
  const md = checklistMarkdown(high, { sourceLine: 'Jira work item AI-7' });
  assert.match(md, /^# EU AI Act obligations: /);
  assert.match(md, new RegExp(`\\*\\*Verdict:\\*\\* ${high.verdict.label}`));
  assert.match(md, /- \*\*Source:\*\* Jira work item AI-7/);
  for (const d of high.duties) {
    assert.ok(md.includes(`**${d.title}**`), d.title);
    if (d.eurlex_url) assert.ok(md.includes(`](${d.eurlex_url})`), `link for ${d.id}`);
  }
  assert.equal((md.match(/^- \[ \] /gm) ?? []).length, high.duties.length);
  assert.match(md, /## In force now/);
  assert.match(md, /Legal information, not legal advice/);
});

test('checklist names duties beyond the short list from duty_ids', () => {
  const md = checklistMarkdown({ ...high, duty_ids: [...high.duties.map((d) => d.id), 'risk_management', 'record_keeping'], duty_count: high.duties.length + 2 });
  assert.match(md, /## 2 more duties/);
  assert.match(md, /- \[ \] Risk management/);
  assert.match(md, /- \[ \] Record keeping/);
});

test('user text cannot break the Markdown', () => {
  const md = checklistMarkdown({ ...high, system: { ...high.system, title: '# Evil [x](http://bad)\n## inject' } });
  const firstLine = md.split('\n')[0];
  assert.equal(firstLine.startsWith('# EU AI Act obligations: '), true);
  assert.ok(!md.includes('\n## inject'));
  assert.ok(!md.includes('[x](http://bad)'));
});

test('checklist refuses an unanswered classification', () => {
  assert.throws(() => checklistMarkdown(fixture('needs-input-role')), /Answer the open question/);
});

test('handler exports from the work item in context and returns the facts used', async () => {
  let seen;
  const run = makeExportChecklist({
    classify: async (r) => { seen = r; return high; },
    readIssue: async (key) => ({ key, summary: 'CV ranker', text: 'CV ranker\n\nranks applicants' }),
  });
  const out = await run({ context: { jira: { issueKey: 'AI-7' } }, role: 'deployer' });
  assert.equal(out.status, 'exported');
  assert.equal(seen.title, 'CV ranker');
  assert.match(out.markdown, /^# EU AI Act obligations: CV ranker/);
  assert.match(out.markdown, /Jira work item AI-7/);
  assert.deepEqual(JSON.parse(out.answersJson), { role: 'deployer' });
});

test('handler passes the open question on with ready answers', async () => {
  const run = makeExportChecklist({ classify: async () => fixture('needs-input-role') });
  const out = await run({ description: 'An AI that ranks applicants', answersJson: '{"human_final_decision": true}' });
  assert.equal(out.status, 'needs_input');
  assert.deepEqual(JSON.parse(out.question.options[0].answersJson), { human_final_decision: true, role: 'provider' });
  await assert.rejects(makeExportChecklist({ classify: async () => high })({}), /Describe the AI system/);
});

test('long titles are cut at a word boundary', () => {
  assert.equal(shortTitle('short name'), 'short name');
  const t = shortTitle('We are building an AI tool that ranks job applicants for our recruiting customer');
  assert.ok(t.endsWith('…') && t.length <= 71 && !t.includes('custome…'), t);
});
