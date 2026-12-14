import { test } from 'node:test';
import assert from 'node:assert/strict';
import { applyChange, compareResults, headline, makeCompareWhatIf, parseChange } from '../../src/rovo/whatif.js';

const duty = (id, extra = {}) => ({ id, title: `T ${id}`, article: `Article ${id}`, eurlex_url: `https://e/${id}`, applies_from: '2027-12-02', in_force: false, ...extra });

const deployer = {
  status: 'classified',
  system: { role: 'deployer', annex_iii_points: [{ point_code: '4(a)' }] },
  verdict: { label: 'HIGH-RISK', plain_label: 'High', why: 'w' },
  duties: [duty('ai_literacy', { in_force: true, applies_from: '2025-02-02' }), duty('deployer_human_oversight')],
  duty_count: 2,
  next_deadline: { date: '2027-12-02', days: 353, duty_count: 1 },
  provenance: { graph_version: 'g' },
  disclaimer: 'Legal information, not legal advice.',
};
const provider = {
  ...deployer,
  system: { role: 'provider', annex_iii_points: [{ point_code: '4(a)' }] },
  duties: [duty('ai_literacy', { in_force: true }), duty('risk_management'), duty('technical_documentation')],
  duty_count: 3,
};
const notHigh = {
  ...deployer,
  verdict: { label: 'NOT HIGH-RISK', plain_label: 'Not high', why: 'w' },
  duties: [duty('ai_literacy', { in_force: true })],
  duty_count: 1,
  next_deadline: null,
};

test('parseChange reads JSON objects', () => {
  assert.deepEqual(parseChange('{"profiles_natural_persons": true}'), { profiles_natural_persons: true });
  assert.deepEqual(parseChange('{"human_final_decision": "no"}'), { human_final_decision: false });
  assert.deepEqual(parseChange({ role: 'Provider' }), { role: 'provider' });
});

test('parseChange reads name=value pairs and lists', () => {
  assert.deepEqual(parseChange('role=provider; human_final_decision=yes'), { role: 'provider', human_final_decision: true });
  assert.deepEqual(parseChange('annex_iii_points=Annex III 4(a), 5(b)'), { annex_iii_points: ['4(a)', '5(b)'] });
  assert.deepEqual(parseChange('annex_iii_points: none'), { annex_iii_points: [] });
  assert.deepEqual(parseChange('human_final_decision=unknown'), { human_final_decision: null });
});

test('parseChange rejects empty or unreadable changes', () => {
  assert.throws(() => parseChange(''), /what should change/);
  assert.throws(() => parseChange('{bad'), /JSON object/);
  assert.throws(() => parseChange('[1,2]'), /Could not read/);
  assert.throws(() => parseChange('{}'), /empty/);
  assert.throws(() => parseChange('just words'), /Could not read/);
});

test('applyChange puts role and points on the request and other facts in answers', () => {
  const base = { description: 'x', role: 'deployer', answers: { human_final_decision: true } };
  const after = applyChange(base, { role: 'provider', annex_iii_points: ['5(b)'], profiles_natural_persons: true });
  assert.deepEqual(after, {
    description: 'x', role: 'provider', annex_iii_points: ['5(b)'],
    answers: { human_final_decision: true, profiles_natural_persons: true },
  });
  assert.deepEqual(base.answers, { human_final_decision: true }, 'baseline is not mutated');
  assert.equal(applyChange({ description: 'x' }, { role: 'deployer' }).answers, undefined);
  assert.throws(() => applyChange(base, { role: 'owner' }), /provider/);
});

test('compareResults lists duties added and removed', () => {
  const c = compareResults(deployer, provider);
  assert.equal(c.verdictChanged, false);
  assert.deepEqual(c.dutiesAdded.map((d) => d.id), ['risk_management', 'technical_documentation']);
  assert.deepEqual(c.dutiesRemoved.map((d) => d.id), ['deployer_human_oversight']);
  assert.equal(c.dutyCountChange, 1);
  assert.equal(c.before.role, 'deployer');
  assert.equal(c.after.role, 'provider');
  assert.equal(c.complete, true);
  assert.equal(c.dutiesAdded[0].url, 'https://e/risk_management');
});

test('compareResults reports a verdict and deadline change', () => {
  const c = compareResults(deployer, notHigh);
  assert.equal(c.verdictChanged, true);
  assert.equal(c.nextDeadlineChanged, true);
  assert.equal(c.after.nextDeadline, null);
  assert.match(headline(c, { exception_no_significant_risk: true }), /changes from HIGH-RISK to NOT HIGH-RISK, 1 duty fewer \(2 → 1\)/);
});

test('compareResults flags partial lists and uses duty_ids when present', () => {
  const truncated = { ...provider, duty_count: 20 };
  assert.equal(compareResults(deployer, truncated).complete, false);
  assert.match(compareResults(deployer, truncated).note, /duty counts are exact/);
  const full = { ...provider, duty_count: 4, duty_ids: ['ai_literacy', 'risk_management', 'technical_documentation', 'record_keeping'] };
  const c = compareResults({ ...deployer, duty_ids: ['ai_literacy', 'deployer_human_oversight'] }, full);
  assert.equal(c.complete, true);
  assert.deepEqual(c.dutiesAdded.map((d) => d.id), ['risk_management', 'technical_documentation', 'record_keeping']);
  assert.equal(c.dutiesAdded[2].title, 'Record keeping');
});

test('headline says when nothing changes', () => {
  assert.equal(headline(compareResults(deployer, deployer), { role: 'deployer' }),
    'With role = deployer, the verdict stays HIGH-RISK, the number of duties stays the same.');
});

test('handler classifies both scenarios from the description', async () => {
  const calls = [];
  const run = makeCompareWhatIf({ classify: async (r) => { calls.push(r); return r.role === 'provider' ? provider : deployer; } });
  const out = await run({ description: 'We rank job applicants', role: 'deployer', change: '{"role":"provider"}' });
  assert.equal(out.status, 'compared');
  assert.equal(calls.length, 2);
  assert.equal(calls[0].role, 'deployer');
  assert.equal(calls[1].role, 'provider');
  assert.match(out.headline, /role = provider/);
  assert.equal(out.source.kind, 'text');
  assert.equal(out.disclaimer, 'Legal information, not legal advice.');
});

test('handler reads the work item in context when no description is given', async () => {
  const run = makeCompareWhatIf({
    classify: async () => deployer,
    readIssue: async (key) => ({ key, summary: 'CV ranker', text: 'CV ranker\n\nranks applicants' }),
  });
  const out = await run({ change: 'profiles_natural_persons=true', context: { jira: { issueKey: 'AI-7' } } });
  assert.equal(out.source.issueKey, 'AI-7');
});

test('handler reads the Confluence page in context', async () => {
  let seen;
  const run = makeCompareWhatIf({
    classify: async (r) => { seen = r; return deployer; },
    readPage: async (id) => ({ id, title: 'Chatbot spec', text: 'Chatbot spec\n\nanswers customers' }),
  });
  const out = await run({ change: 'role=provider', context: { confluence: { contentId: '123' } } });
  assert.equal(out.source.pageId, '123');
  assert.equal(seen.title, 'Chatbot spec');
});

test('handler returns the open question of the baseline first', async () => {
  const question = { id: 'role', question: 'Do you build it?', options: [] };
  const run = makeCompareWhatIf({ classify: async () => ({ status: 'needs_input', question, candidate_uses: [], disclaimer: 'd' }) });
  const out = await run({ description: 'x', change: 'profiles_natural_persons=true' });
  assert.equal(out.status, 'needs_input');
  assert.equal(out.which, 'before');
  assert.match(out.howToAnswer, /answersJson/);
});

test('handler returns the open question of the changed scenario', async () => {
  const question = { id: 'human_final_decision', question: 'Does a human decide?', options: [{ label: 'Yes', facts: { human_final_decision: true } }] };
  const run = makeCompareWhatIf({
    classify: async (r) => (r.answers?.exception_task_codes ? { status: 'needs_input', question } : deployer),
  });
  const out = await run({ description: 'x', change: '{"exception_task_codes": ["narrow_procedural"]}' });
  assert.equal(out.which, 'after');
  assert.match(out.howToAnswer, /"change" exactly as given/);
  assert.equal(out.disclaimer.startsWith('Legal information'), true);
  assert.deepEqual(JSON.parse(out.question.options[0].change), { exception_task_codes: ['narrow_procedural'], human_final_decision: true });
});

test('handler explains what is missing without a system', async () => {
  const run = makeCompareWhatIf({ classify: async () => deployer });
  await assert.rejects(run({ change: 'role=provider' }), /Describe the AI system/);
  await assert.rejects(run({ description: 'x' }), /what should change/);
});
