// The Jira and Confluence readers/writers and the Rovo/MCP action handlers, against a fake Forge API.
import { test, mock, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

const calls = [];
let jiraRoutes = {};
let confluenceRoutes = {};
let fetchReply = null;

const reply = (status, body) => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => body,
  text: async () => (body === undefined ? '' : JSON.stringify(body)),
});

function dispatch(table, product) {
  return async (path, init = {}) => {
    const method = init.method ?? 'GET';
    calls.push({ product, method, path, body: init.body ? JSON.parse(init.body) : undefined });
    const handler = table[`${method} ${path.split('?')[0]}`];
    if (!handler) return reply(404, { errorMessages: ['not found'] });
    return handler(init.body ? JSON.parse(init.body) : undefined);
  };
}

const route = (strings, ...values) => strings.reduce((out, s, i) => out + s + (i < values.length ? encodeURIComponent(values[i]) : ''), '');
const asUser = () => ({ requestJira: dispatch(jiraRoutes, 'jira'), requestConfluence: dispatch(confluenceRoutes, 'confluence') });

mock.module('@forge/api', {
  defaultExport: { asUser, asApp: asUser },
  namedExports: {
    route,
    fetch: async (url, init) => {
      calls.push({ product: 'actpath', method: init.method, path: url, body: init.body ? JSON.parse(init.body) : undefined });
      return fetchReply(url, init.body ? JSON.parse(init.body) : undefined);
    },
  },
});

// The real @forge/resolver is CommonJS; the Forge bundler unwraps its default export, Node does not.
class FakeResolver {
  constructor() { this.defs = {}; }
  define(name, fn) { this.defs[name] = fn; }
  getDefinitions() { return this.defs; }
}
mock.module('@forge/resolver', { defaultExport: FakeResolver });

const { readIssue, readSavedResult, saveResult, listClassified } = await import('../src/jira.js');
const { readPage } = await import('../src/confluence.js');
const handlers = await import('../src/index.js');

const adf = (text) => ({ type: 'doc', version: 1, content: [{ type: 'paragraph', content: [{ type: 'text', text }] }] });
const ISSUE = { key: 'AI-7', fields: { summary: 'CV ranker', description: adf('We use a vendor AI that ranks job applicants.'), labels: ['team-x', 'aiact-minimal'], project: { key: 'AI' } } };

const classified = (label = 'HIGH-RISK', role = 'deployer') => ({
  status: 'classified',
  system: { title: 'CV ranker', role, annex_iii_points: [{ point_code: '4(a)' }], understood: [] },
  verdict: { label, plain_label: 'p', why: 'w', legal_basis: [], verified: true },
  duties: [{ id: 'ai_literacy', title: 'Literacy', summary: 's', article: 'Article 4(1)', eurlex_url: 'https://eur-lex.europa.eu/a', applies_from: '2025-02-02', in_force: true, verified: true }],
  duty_count: 1,
  duty_ids: ['ai_literacy'],
  next_deadline: { date: '2027-12-02', days: 353, duty_count: 6 },
  candidate_uses: [],
  citations: [{ article: 'Article 4(1)', eurlex_url: 'https://eur-lex.europa.eu/a' }],
  provenance: { graph_version: 'g', as_of: '2026-12-14', verified_claims: 2, total_claims: 2 },
  disclaimer: 'Legal information, not legal advice.',
});

beforeEach(() => {
  calls.length = 0;
  jiraRoutes = { 'GET /rest/api/3/issue/AI-7': () => reply(200, ISSUE) };
  confluenceRoutes = {};
  fetchReply = () => reply(200, classified());
});

// ---- jira.js ------------------------------------------------------------------------------------------

test('readIssue returns summary, flattened description and labels', async () => {
  const issue = await readIssue(' ai-7 ');
  assert.equal(issue.key, 'AI-7');
  assert.equal(issue.text, 'CV ranker\n\nWe use a vendor AI that ranks job applicants.');
  assert.deepEqual(issue.labels, ['team-x', 'aiact-minimal']);
  assert.equal(issue.projectKey, 'AI');
});

test('readIssue rejects bad keys before calling Jira and explains 404 and 403', async () => {
  await assert.rejects(readIssue('drop table'), /not a Jira work item key/);
  assert.equal(calls.length, 0);
  await assert.rejects(readIssue('AI-8'), /not found, or you do not have permission/);
  jiraRoutes['GET /rest/api/3/issue/AI-9'] = () => reply(403, {});
  await assert.rejects(readIssue('AI-9'), /do not have permission/);
});

test('readSavedResult returns null when nothing is saved', async () => {
  assert.equal(await readSavedResult('AI-7'), null);
  jiraRoutes['GET /rest/api/3/issue/AI-7/properties/actpath-classification'] = () => reply(200, { value: { riskLabel: 'HIGH-RISK' } });
  assert.deepEqual(await readSavedResult('AI-7'), { riskLabel: 'HIGH-RISK' });
});

test('saveResult writes the property, swaps the aiact label and comments', async () => {
  jiraRoutes['PUT /rest/api/3/issue/AI-7/properties/actpath-classification'] = () => reply(200, {});
  jiraRoutes['PUT /rest/api/3/issue/AI-7'] = () => reply(204);
  jiraRoutes['POST /rest/api/3/issue/AI-7/comment'] = () => reply(201, { id: '10001' });
  const issue = await readIssue('AI-7');
  calls.length = 0;
  const saved = await saveResult(issue, classified(), { role: 'deployer' });
  assert.deepEqual(saved, { issueKey: 'AI-7', label: 'aiact-high-risk', property: saved.property, commentId: '10001' });
  const [property, labels, comment] = calls;
  assert.equal(property.body.riskLabel, 'HIGH-RISK');
  assert.equal(property.body.nextDeadline, '2027-12-02');
  assert.deepEqual(labels.body, { update: { labels: [{ remove: 'aiact-minimal' }, { add: 'aiact-high-risk' }] } });
  assert.equal(comment.body.body.type, 'doc');
});

test('saveResult skips the label update when the label is already right', async () => {
  jiraRoutes['PUT /rest/api/3/issue/AI-7/properties/actpath-classification'] = () => reply(200, {});
  jiraRoutes['POST /rest/api/3/issue/AI-7/comment'] = () => reply(201, { id: '1' });
  await saveResult({ key: 'AI-7', labels: ['aiact-high-risk'] }, classified(), {});
  assert.deepEqual(calls.map((c) => c.method), ['PUT', 'POST']);
});

test('saveResult refuses an unanswered classification', async () => {
  await assert.rejects(saveResult({ key: 'AI-7', labels: [] }, { status: 'needs_input' }, {}), /Answer the open question/);
  assert.equal(calls.length, 0);
});

test('listClassified builds safe JQL and counts by risk', async () => {
  jiraRoutes['POST /rest/api/3/search/jql'] = () => reply(200, { issues: [
    { key: 'AI-1', fields: { summary: 'a', status: { name: 'To Do' } }, properties: { 'actpath-classification': { riskLabel: 'HIGH-RISK', nextDeadline: '2027-12-02' } } },
    { key: 'AI-2', fields: { summary: 'b', status: { name: 'Done' } }, properties: { 'actpath-classification': { riskLabel: 'HIGH-RISK' } } },
    { key: 'AI-3', fields: { summary: 'c' }, properties: {} },
  ] });
  const out = await listClassified({ projectKey: 'ai', riskLabel: 'high-risk' });
  assert.equal(out.jql, 'aiActRisk IS NOT EMPTY AND project = "AI" AND aiActRisk = "HIGH-RISK" ORDER BY aiActNextDeadline ASC, updated DESC');
  assert.deepEqual(out.counts, { 'HIGH-RISK': 2, unknown: 1 });
  assert.equal(out.issues[0].nextDeadline, '2027-12-02');
  assert.deepEqual(calls[0].body.properties, ['actpath-classification']);
  await assert.rejects(listClassified({ projectKey: 'AI" OR 1=1' }), /not a Jira project key/);
  await assert.rejects(listClassified({ riskLabel: 'SCARY' }), /riskLabel must be one of/);
});

// ---- confluence.js ------------------------------------------------------------------------------------

test('readPage returns title and storage body as text', async () => {
  confluenceRoutes['GET /wiki/api/v2/pages/42'] = () => reply(200, { title: 'Chatbot', spaceId: '9', body: { storage: { value: '<p>Answers customers</p>' } } });
  const page = await readPage('42');
  assert.equal(page.text, 'Chatbot\n\nAnswers customers');
  assert.equal(calls[0].path, '/wiki/api/v2/pages/42?body-format=storage');
  await assert.rejects(readPage('../admin'), /not a Confluence page ID/);
  await assert.rejects(readPage('43'), /not found/);
});

// ---- index.js action handlers ---------------------------------------------------------------------------

test('classifyJiraIssue uses the work item in context and returns the agent shape', async () => {
  const out = await handlers.classifyJiraIssue({ context: { jira: { issueKey: 'AI-7' } } });
  assert.equal(out.status, 'classified');
  assert.equal(out.source.issueKey, 'AI-7');
  assert.equal(out.verdict.label, 'HIGH-RISK');
  const post = calls.find((c) => c.product === 'actpath');
  assert.equal(post.path, 'https://actpath-eu.vercel.app/api/forge/classify');
  assert.match(post.body.description, /ranks job applicants/);
});

test('handlers return an error object instead of throwing', async () => {
  assert.deepEqual(await handlers.classifyJiraIssue({}), { status: 'error', error: 'Which work item? Give a key such as AI-12, or open the work item first.' });
  fetchReply = () => reply(422, { error: { message: 'description too long' } });
  const out = await handlers.classifyAiSystem({ description: 'x' });
  assert.equal(out.status, 'error');
  assert.match(out.error, /description too long/);
});

test('classifyConfluencePage reads the page in context', async () => {
  confluenceRoutes['GET /wiki/api/v2/pages/42'] = () => reply(200, { title: 'Chatbot', body: { storage: { value: '<p>Answers customers</p>' } } });
  const out = await handlers.classifyConfluencePage({ context: { confluence: { contentId: '42' } } });
  assert.equal(out.source.pageId, '42');
});

test('saveClassificationToIssue returns the label and JQL after saving', async () => {
  jiraRoutes['PUT /rest/api/3/issue/AI-7/properties/actpath-classification'] = () => reply(200, {});
  jiraRoutes['PUT /rest/api/3/issue/AI-7'] = () => reply(204);
  jiraRoutes['POST /rest/api/3/issue/AI-7/comment'] = () => reply(201, { id: '5' });
  const out = await handlers.saveClassificationToIssue({ issueKey: 'AI-7' });
  assert.equal(out.status, 'saved');
  assert.equal(out.label, 'aiact-high-risk');
  assert.equal(out.searchWithJql, 'aiActRisk = "HIGH-RISK"');
});

test('saveClassificationToIssue asks the open question instead of saving', async () => {
  fetchReply = () => reply(200, { status: 'needs_input', system: {}, question: { id: 'role', question: 'Who built it?', options: [] }, candidate_uses: [], disclaimer: 'd' });
  const out = await handlers.saveClassificationToIssue({ issueKey: 'AI-7' });
  assert.equal(out.status, 'needs_input');
  assert.equal(calls.filter((c) => c.method === 'PUT').length, 0);
});

test('compareWhatIf runs both scenarios through the classify endpoint', async () => {
  fetchReply = (_, body) => reply(200, body.role === 'provider' ? { ...classified('HIGH-RISK', 'provider'), duty_count: 3, duty_ids: ['ai_literacy', 'risk_management', 'technical_documentation'] } : classified());
  const out = await handlers.compareWhatIf({ issueKey: 'AI-7', change: '{"role":"provider"}' });
  assert.equal(out.status, 'compared');
  assert.deepEqual(out.dutiesAdded.map((d) => d.id), ['risk_management', 'technical_documentation']);
  assert.equal(calls.filter((c) => c.product === 'actpath').length, 2);
  assert.deepEqual(await handlers.compareWhatIf({ issueKey: 'AI-7' }), { status: 'error', error: 'Say what should change, for example {"profiles_natural_persons": true} or role=provider.' });
});

// ---- UI resolver ------------------------------------------------------------------------------------

test('resolver classifies the issue in the panel context and rejects other contexts', async () => {
  const defs = handlers.resolver;
  const ok = await defs.classifyIssue({ payload: { role: 'deployer' }, context: { extension: { issue: { key: 'AI-7' } } } });
  assert.equal(ok.ok, true);
  assert.equal(ok.request.role, 'deployer');
  const bad = await defs.classifyIssue({ payload: {}, context: { extension: {} } });
  assert.equal(bad.ok, false);
  assert.match(bad.error, /Open a work item/);
});

// ---- Error codes: the panel tells a missing backend, a slow one, a broken one and a refused one apart ----------

test('ActPath API failures carry a code the panel can explain, and only transient ones are retried', async () => {
  const cases = [
    [() => reply(404, undefined), 'api_not_found', true, /HTTP 404/, 1],
    [() => reply(500, { error: { message: 'boom' } }), 'api_server', true, /HTTP 500/, 2],
    [() => reply(401, undefined), 'api_auth', false, /HTTP 401/, 1],
    [() => reply(429, undefined), 'api_server', true, /busy/, 1],
    [() => reply(422, { error: { message: 'Describe the system in more words.' } }), 'api_rejected', false, /more words/, 1],
    [() => { throw new TypeError('fetch failed'); }, 'api_network', true, /could not connect/, 2],
    [() => { throw Object.assign(new Error('aborted'), { name: 'AbortError' }); }, 'api_timeout', true, /did not answer within/, 2],
  ];
  for (const [answer, code, retryable, message, attempts] of cases) {
    calls.length = 0;
    fetchReply = answer;
    const out = await handlers.resolver.classifyIssue({ payload: {}, context: { extension: { issue: { key: 'AI-7' } } } });
    assert.equal(out.ok, false, code);
    assert.equal(out.code, code);
    assert.equal(out.retryable, retryable, code);
    assert.match(out.error, message);
    assert.equal(calls.filter((c) => c.product === 'actpath').length, attempts, `${code} attempts`);
  }
});

test('Jira and Confluence failures keep their own codes, separate from the ActPath API', async () => {
  const missing = await handlers.resolver.classifyIssue({ payload: {}, context: { extension: { issue: { key: 'AI-404' } } } });
  assert.deepEqual([missing.code, missing.retryable], ['not_found', false]);
  const noContext = await handlers.resolver.classifyIssue({ payload: {}, context: { extension: {} } });
  assert.equal(noContext.code, 'invalid_input');
  // The agent actions keep their plain { status, error } shape.
  assert.deepEqual(Object.keys(await handlers.classifyJiraIssue({})), ['status', 'error']);
});
