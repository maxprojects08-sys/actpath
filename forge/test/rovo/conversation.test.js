// Conversation tests: drive the action handlers turn by turn the way the agent prompt tells Rovo to, and check
// that every field the prompt (and the MCP skill) tells the model to read is really in the action output.
import { test, mock, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const fixture = (name) => JSON.parse(readFileSync(join(root, 'test/fixtures', `${name}.json`), 'utf8'));
const prompt = readFileSync(join(root, 'prompts/agent.md'), 'utf8');
const skill = readFileSync(join(root, 'skills/actpath-eu-ai-act/SKILL.md'), 'utf8');

// A fake classify endpoint with the backend's decision rule: no role → ask; otherwise answer by role and points.
const requests = [];
function backend(request) {
  requests.push(request);
  if (!request.role) return fixture('needs-input-role');
  if (Array.isArray(request.annex_iii_points) && request.annex_iii_points.length === 0) return fixture('classified-minimal');
  const high = fixture('classified-high-risk');
  if (request.role === 'provider') {
    return { ...high, system: { ...high.system, role: 'provider' }, duty_count: high.duty_count + 2,
      duty_ids: [...(high.duty_ids ?? high.duties.map((d) => d.id)), 'risk_management', 'technical_documentation'] };
  }
  return { ...high, duty_ids: high.duty_ids ?? high.duties.map((d) => d.id), duty_count: high.duties.length };
}

const reply = (status, body) => ({ ok: status < 300, status, json: async () => body, text: async () => JSON.stringify(body) });
mock.module('@forge/api', {
  defaultExport: { asUser: () => ({ requestJira: async () => reply(404, {}), requestConfluence: async () => reply(404, {}) }) },
  namedExports: {
    route: (s, ...v) => s.reduce((o, p, i) => o + p + (i < v.length ? v[i] : ''), ''),
    fetch: async (_url, init) => reply(200, backend(JSON.parse(init.body))),
  },
});
class FakeResolver { define() {} getDefinitions() { return {}; } }
mock.module('@forge/resolver', { defaultExport: FakeResolver });
const { classifyAiSystem, compareWhatIf, exportObligationsChecklist } = await import('../../src/index.js');

beforeEach(() => { requests.length = 0; });

const CV = 'An AI tool that ranks job applicants before a recruiter sees them.';

test('turn by turn: question, answer by option, verdict, what-if, follow-up on the scenario', async () => {
  // Turn 1: "Is our CV ranker high-risk?" → the agent classifies the description as the user wrote it.
  const first = await classifyAiSystem({ description: CV });
  assert.equal(first.status, 'needs_input');
  assert.equal(first.question.id, 'role');
  assert.ok(first.question.options.every((o) => o.label && o.answersJson), 'every option has a label to show and an answersJson to send');

  // Turn 2: the user picks "We use an AI built by someone else" → the agent sends that option's answersJson as is.
  const option = first.question.options.find((o) => o.value === 'deployer');
  const second = await classifyAiSystem({ description: CV, answersJson: option.answersJson });
  assert.equal(second.status, 'classified');
  assert.equal(requests.at(-1).role, 'deployer');
  for (const field of ['label', 'plain_label', 'why']) assert.ok(second.verdict[field], `verdict.${field}`);
  for (const duty of second.duties) for (const field of ['title', 'article', 'appliesFrom']) assert.ok(field in duty, `duty.${field}`);
  assert.ok(second.nextDeadline && 'date' in second.nextDeadline);
  assert.deepEqual(JSON.parse(second.answersJson), { role: 'deployer' }, 'the confirmed facts come back for follow-ups');
  assert.ok(second.disclaimer);

  // Turn 3: "What if we built it ourselves?" → compare-what-if with the same answers and only the change.
  const third = await compareWhatIf({ description: CV, answersJson: second.answersJson, change: '{"role": "provider"}' });
  assert.equal(third.status, 'compared');
  assert.match(third.headline, /role = provider/);
  assert.deepEqual(third.dutiesAdded.map((d) => d.id), ['risk_management', 'technical_documentation']);
  assert.equal(third.complete, true);
  assert.deepEqual(JSON.parse(third.scenarioAnswersJson), { role: 'provider' });

  // Turn 4: "OK, show me everything for that scenario on 2 August 2027" → classify with the scenario's answers and asOf.
  const fourth = await classifyAiSystem({ description: CV, answersJson: third.scenarioAnswersJson, asOf: '2027-08-02' });
  assert.equal(fourth.status, 'classified');
  assert.equal(requests.at(-1).role, 'provider');
  assert.equal(requests.at(-1).as_of, '2027-08-02');
});

test('answers accumulate across questions without the agent merging JSON', async () => {
  const first = await classifyAiSystem({ description: CV, annexIiiPoints: '4(a)', answersJson: '{"human_final_decision": true}' });
  assert.equal(first.status, 'needs_input');
  const chosen = JSON.parse(first.question.options[0].answersJson);
  assert.deepEqual(chosen, { human_final_decision: true, annex_iii_points: ['4(a)'], role: 'provider' });
  const second = await classifyAiSystem({ description: CV, answersJson: first.question.options[0].answersJson });
  assert.equal(second.status, 'classified');
  assert.deepEqual(requests.at(-1).annex_iii_points, ['4(a)']);
  assert.deepEqual(requests.at(-1).answers, { human_final_decision: true });
});

test('"none of these" Annex III uses is a real answer, not a missing one', async () => {
  const out = await classifyAiSystem({ description: CV, role: 'deployer', annexIiiPoints: 'none' });
  assert.equal(out.verdict.label, 'MINIMAL');
  assert.deepEqual(JSON.parse(out.answersJson), { role: 'deployer', annex_iii_points: [] });
});

test('a what-if on a system with an open question asks it first, with ready answers', async () => {
  const out = await compareWhatIf({ description: CV, change: 'profiles_natural_persons=true' });
  assert.equal(out.status, 'needs_input');
  assert.equal(out.which, 'before');
  const next = await compareWhatIf({ description: CV, change: 'profiles_natural_persons=true', answersJson: out.question.options[1].answersJson });
  assert.equal(next.status, 'compared');
});

test('errors come back as a message the agent can relay, never as a thrown exception', async () => {
  const out = await classifyAiSystem({ description: CV, role: 'owner' });
  assert.equal(out.status, 'error');
  assert.match(out.error, /provider/);
  const bad = await compareWhatIf({ description: CV, change: 'stop profiling' });
  assert.equal(bad.status, 'error');
  assert.match(bad.error, /name=value/);
});

// ---- prompt and skill contract --------------------------------------------------------------------------

const FIELDS = ['needs_input', 'classified', 'plain_label', 'why', 'candidateUses', 'answersJson', 'headline', 'dutiesAdded', 'dutiesRemoved', 'complete', 'which', 'nextDeadline'];

test('the prompt names only fields the actions return', async () => {
  const classified = await classifyAiSystem({ description: CV, role: 'deployer' });
  const asking = await classifyAiSystem({ description: CV });
  const compared = await compareWhatIf({ description: CV, role: 'deployer', change: '{"role":"provider"}' });
  const pending = await compareWhatIf({ description: CV, change: 'role=provider' });
  const exported = await exportObligationsChecklist({ description: CV, role: 'deployer' });
  assert.equal(exported.status, 'exported');
  const seen = JSON.stringify([classified, asking, compared, pending, exported]);
  for (const field of FIELDS) {
    if (prompt.includes(`"${field}"`) || prompt.includes(field)) assert.ok(seen.includes(field), `prompt mentions ${field}`);
  }
  const quoted = [...prompt.matchAll(/"([a-zA-Z_]+)"/g)].map((m) => m[1]);
  const allowedWords = new Set(['change', 'facts', 'before', 'after', 'role', 'description', 'url', 'error', 'status']);
  for (const name of quoted) {
    // snake_case names other than output fields are facts the user can set, quoted as examples.
    if (allowedWords.has(name) || /^[A-Z]/.test(name) || (name.includes('_') && !FIELDS.includes(name))) continue;
    assert.ok(seen.includes(`"${name}"`) || seen.includes(name), `prompt quotes "${name}" but no action output has it`);
  }
});

test('prompt and skill cover every agent action, the error status and the disclaimer', async () => {
  const { parse } = await import('yaml');
  const manifest = parse(readFileSync(join(root, 'manifest.yml'), 'utf8'));
  for (const key of manifest.modules['rovo:agent'][0].actions) assert.ok(prompt.includes(key), `prompt mentions ${key}`);
  for (const key of manifest.modules['rovo:mcp'][0].tools) assert.ok(skill.includes(key), `SKILL.md mentions ${key}`);
  assert.match(prompt, /"error"/, 'prompt says what to do with status "error"');
  assert.match(prompt, /Legal information, not legal advice\./);
  assert.match(skill, /Legal information, not legal advice\./);
});
