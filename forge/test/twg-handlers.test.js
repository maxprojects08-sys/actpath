// The Teamwork Graph actions and panel resolvers end to end, against a fake Jira, a fake Teamwork Graph, a fake
// connector SDK and a fake ActPath API. Covers the fallback plan: whatever Teamwork Graph does (401, empty results,
// partial GraphQL errors, hanging), the work item is still classified, and publishing only happens when it should.
import { test, mock, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

const CLOUD = '780ea2eb-1f8f-4ef9-85c7-17c399d97850';
const SITE = 'https://demo.atlassian.net';
const adf = (text) => ({ type: 'doc', version: 1, content: [{ type: 'paragraph', content: [{ type: 'text', text }] }] });

const reply = (status, body) => ({ ok: status >= 200 && status < 300, status, json: async () => body, text: async () => JSON.stringify(body ?? null) });
const edges = (...nodes) => ({ edges: nodes.map((node) => ({ node })), pageInfo: { hasNextPage: false, endCursor: null } });

let state;
beforeEach(() => {
  state = {
    calls: [],
    graph: {},                 // root field -> data | { http } | Error | 'hang'
    security: null,
    admin: true,
    kv: {},
    setObjects: (req) => ({ success: true, results: { accepted: req.objects.map(() => ({})) } }),
    classifyBodies: [],
  };
});

const route = (strings, ...values) => strings.reduce((out, s, i) => out + s + (i < values.length ? encodeURIComponent(values[i]) : ''), '');

async function requestJira(path) {
  state.calls.push(`jira ${path.split('?')[0]}`);
  if (path.startsWith('/rest/api/3/issue/PLAT-11?fields=summary')) {
    return reply(200, { key: 'PLAT-11', fields: { summary: 'Train the scoring model', description: adf('Train the scoring model for the ranking service.'), labels: [], project: { key: 'PLAT' } } });
  }
  if (path.startsWith('/rest/api/3/issue/PLAT-11?fields=security')) return reply(200, { id: '10011', key: 'PLAT-11', fields: { security: state.security } });
  if (path.startsWith('/rest/api/3/serverInfo')) return reply(200, { baseUrl: SITE });
  if (path.startsWith('/rest/api/3/mypermissions')) return reply(200, { permissions: { ADMINISTER_PROJECTS: { havePermission: state.admin } } });
  return reply(404, { errorMessages: ['not found'] });
}

async function requestTeamworkGraph(query, variables) {
  const field = Object.keys(state.graph).find((f) => query.includes(`${f}(`));
  state.calls.push(`twg ${field ?? 'unknown'}`);
  state.twgIds = [...(state.twgIds ?? []), variables?.id];
  const answer = field ? state.graph[field] : state.graph.__default;
  if (answer === 'hang') return new Promise(() => {});
  if (answer instanceof Error) throw answer;
  if (answer?.http) return reply(answer.http, { message: 'Unauthorized' });
  if (answer?.graphqlError) return reply(200, { data: { [field]: null }, errors: [{ message: answer.graphqlError }] });
  if (answer === undefined) return reply(200, { data: { [field ?? 'x']: edges() } });
  return reply(200, { data: { [field]: answer } });
}

const classified = {
  status: 'classified',
  system: { role: 'provider', annex_iii_points: [{ point_code: '4(a)' }], understood: [] },
  verdict: { label: 'HIGH-RISK', plain_label: 'High-risk AI system', why: 'Annex III 4(a).', legal_basis: [], verified: true },
  duties: [{ id: 'x', title: 'Risk management', summary: 's', article: 'Article 9', applies_from: '2027-12-02', in_force: false, verified: true }],
  duty_count: 1, next_deadline: null, candidate_uses: [], citations: [],
  provenance: { graph_version: 'v', as_of: '2026-12-14', verified_claims: 2, total_claims: 2 },
  disclaimer: 'Legal information, not legal advice.',
};

mock.module('@forge/api', {
  defaultExport: { asUser: () => ({ requestJira, requestTeamworkGraph }), asApp: () => ({ requestJira }) },
  namedExports: {
    route,
    fetch: async (url, init) => {
      state.calls.push(`actpath ${new URL(url).pathname}`);
      const body = init?.body ? JSON.parse(init.body) : undefined;
      if (url.endsWith('/api/forge/classify')) {
        state.classifyBodies.push(body);
        const hasContext = /Context from Teamwork Graph/.test(body.description);
        return reply(200, hasContext ? classified : { ...classified, status: 'needs_input', verdict: null, duties: [], question: { id: 'role', question: 'Do you build it?', options: [] } });
      }
      return reply(200, { ok: true });
    },
  },
});
mock.module('@forge/kvs', { namedExports: { kvs: { get: async (k) => state.kv[k], set: async (k, v) => { state.kv[k] = v; } } } });
mock.module('@forge/teamwork-graph', {
  namedExports: {
    graph: {
      setObjects: async (req) => { state.calls.push(`connector setObjects ${req.connectionId}`); state.lastObjects = req.objects; return state.setObjects(req); },
      deleteObjectsByExternalId: async (req) => { state.calls.push(`connector delete ${req.externalIds[0]}`); return { success: true }; },
    },
  },
});

const twg = await import('../src/twg/index.js');
const payload = { issueKey: 'PLAT-11', context: { cloudId: CLOUD, siteUrl: SITE } };

const richGraph = () => ({
  jiraWorkItemHierarchy: edges({ __typename: 'JiraWorkItem', key: 'PLAT-10', summary: 'Hiring assistant', description: 'We build an AI that ranks job applicants.' }),
  jiraWorkItemComments: edges({ __typename: 'JiraWorkItemComment', id: 'c1', content: 'HR makes the final decision on every candidate.' }),
  jiraWorkItemGoals: edges(),
  jiraWorkItemDevelopmentArtifacts: edges(),
});

test('graph context reaches ActPath and the agent is told what was used', async () => {
  state.graph = richGraph();
  const out = await twg.classifyJiraIssueWithContext(payload);
  assert.equal(out.status, 'classified');
  assert.equal(out.teamworkGraph.summary, 'Used 1 related work item and 1 comment from Teamwork Graph.');
  const sent = state.classifyBodies[0].description;
  assert.match(sent, /^Train the scoring model/);
  assert.match(sent, /Related work items: Hiring assistant — We build an AI that ranks job applicants\./);
  assert.match(sent, /Comments: HR makes the final decision/);
  assert.deepEqual(out.teamworkGraph.sources.map((s) => [s.id, s.status]), [['relatedWorkItems', 'ok'], ['comments', 'ok'], ['goals', 'empty'], ['pullRequests', 'empty']]);
});

test('the site URL comes from the Forge context, so no serverInfo call is needed', async () => {
  state.graph = richGraph();
  await twg.classifyJiraIssueWithContext(payload);
  assert.ok(!state.calls.includes('jira /rest/api/3/serverInfo'));
  assert.deepEqual([...new Set(state.twgIds)], [`ari:cloud:jira:${CLOUD}:issue/10011`]);
});

test('fallback: Teamwork Graph answers 401 everywhere, the work item is still classified on its own text', async () => {
  state.graph = { jiraWorkItemHierarchy: { http: 401 }, jiraWorkItemComments: { http: 401 }, jiraWorkItemGoals: { http: 401 }, jiraWorkItemDevelopmentArtifacts: { http: 401 } };
  const out = await twg.classifyJiraIssueWithContext(payload);
  assert.equal(out.status, 'needs_input', 'no context, so ActPath asks its question instead of guessing');
  assert.doesNotMatch(state.classifyBodies[0].description, /Context from Teamwork Graph/);
  assert.match(out.teamworkGraph.summary, /No extra context/);
  assert.ok(out.teamworkGraph.sources.every((s) => s.status === 'error' && /HTTP 401/.test(s.error)));
});

test('fallback: empty results (a scope not granted) are reported as empty, not as errors', async () => {
  state.graph = { jiraWorkItemHierarchy: edges(), jiraWorkItemComments: edges(), jiraWorkItemGoals: edges(), jiraWorkItemDevelopmentArtifacts: edges() };
  const out = await twg.classifyJiraIssueWithContext(payload);
  assert.ok(out.teamworkGraph.sources.every((s) => s.status === 'empty'));
  assert.match(out.teamworkGraph.summary, /No extra context/);
});

test('fallback: one GraphQL error and one thrown error do not stop the other sources', async () => {
  state.graph = richGraph();
  state.graph.jiraWorkItemGoals = { graphqlError: 'Field "jiraWorkItemGoals" changed in Preview' };
  state.graph.jiraWorkItemDevelopmentArtifacts = new Error('socket hang up');
  const out = await twg.classifyJiraIssueWithContext(payload);
  assert.equal(out.status, 'classified');
  const byId = Object.fromEntries(out.teamworkGraph.sources.map((s) => [s.id, s]));
  assert.equal(byId.goals.status, 'error');
  assert.match(byId.goals.error, /changed in Preview/);
  assert.equal(byId.pullRequests.status, 'error');
  assert.equal(byId.comments.status, 'ok');
});

test('fallback: a hanging Teamwork Graph query is cut off and the classification still answers', { timeout: 15000 }, async () => {
  state.graph = richGraph();
  state.graph.jiraWorkItemGoals = 'hang';
  const started = Date.now();
  const out = await twg.classifyJiraIssueWithContext(payload);
  assert.ok(Date.now() - started < 8000, 'answered within the per-query limit');
  assert.equal(out.status, 'classified');
  const goals = out.teamworkGraph.sources.find((s) => s.id === 'goals');
  assert.equal(goals.status, 'error');
  assert.match(goals.error, /did not answer/);
});

test('fallback: without a cloud id the graph is skipped and the work item is classified anyway', async () => {
  state.graph = richGraph();
  const out = await twg.classifyJiraIssueWithContext({ issueKey: 'PLAT-11', context: { siteUrl: SITE } });
  assert.equal(out.status, 'needs_input');
  assert.match(out.teamworkGraph.summary, /could not be read/);
  assert.ok(!state.calls.some((c) => c.startsWith('twg ')));
});

test('publishing: classified with context and written to every connection, as a project admin', async () => {
  state.graph = richGraph();
  state.kv['twg-connections'] = ['conn-1'];
  const out = await twg.publishFindingToGraph(payload);
  assert.equal(out.teamworkGraph.publication.published, true);
  assert.ok(state.calls.includes('connector setObjects conn-1'));
  const doc = state.lastObjects[0];
  assert.equal(doc.url, `${SITE}/browse/PLAT-11`);
  assert.deepEqual(doc.associations.set[0].values, ['PLAT-11']);
  assert.doesNotMatch(JSON.stringify(doc), /Train the scoring model/, 'the work item text never goes into the site-wide finding');
});

test('publishing: refused for someone who is not a project admin, before anything is classified', async () => {
  state.graph = richGraph();
  state.admin = false;
  state.kv['twg-connections'] = ['conn-1'];
  const out = await twg.publishFindingToGraph(payload);
  assert.equal(out.status, 'error');
  assert.match(out.error, /project admin/);
  assert.ok(!state.calls.some((c) => c.startsWith('connector') || c.startsWith('actpath')));
});

test('publishing: refused for a work item under an issue security level', async () => {
  state.graph = richGraph();
  state.security = { id: '10000', name: 'Board only' };
  state.kv['twg-connections'] = ['conn-1'];
  const out = await twg.publishFindingToGraph(payload);
  assert.equal(out.status, 'error');
  assert.match(out.error, /issue security level/);
  assert.ok(!state.calls.some((c) => c.startsWith('connector')));
});

test('publishing: no connector connected yet is a clear, non-fatal answer', async () => {
  state.graph = richGraph();
  const out = await twg.publishFindingToGraph(payload);
  assert.equal(out.status, 'classified');
  assert.equal(out.teamworkGraph.publication.reason, 'not_connected');
});

test('publishing: an open question means nothing is published', async () => {
  state.graph = { jiraWorkItemHierarchy: { http: 401 } };
  state.kv['twg-connections'] = ['conn-1'];
  const out = await twg.publishFindingToGraph(payload);
  assert.equal(out.status, 'needs_input');
  assert.equal(out.teamworkGraph.publication, null);
  assert.ok(!state.calls.some((c) => c.startsWith('connector')));
});

test('panel resolvers take the work item from the panel context, and withdraw needs admin rights', async () => {
  state.graph = richGraph();
  state.kv['twg-connections'] = ['conn-1'];
  const context = { cloudId: CLOUD, siteUrl: SITE, extension: { issue: { key: 'PLAT-11' } } };
  const ctx = await twg.panelGraphContext({ context });
  assert.equal(ctx.status, 'ok');
  assert.match(ctx.summary, /1 related work item and 1 comment/);
  const pub = await twg.panelPublishFinding({ context, answers: {} });
  assert.equal(pub.status, 'ok');
  assert.equal(pub.publication.published, true);
  const gone = await twg.panelWithdrawFinding({ context });
  assert.equal(gone.withdrawn, true);
  assert.ok(state.calls.includes('connector delete actpath-eu-ai-act-PLAT-11'));
  state.admin = false;
  const refused = await twg.panelWithdrawFinding({ context });
  assert.equal(refused.status, 'error');
});

test('panel check with context: verdict from the graph-enriched text, never the context itself', async () => {
  state.graph = richGraph();
  const context = { cloudId: CLOUD, siteUrl: SITE, extension: { issue: { key: 'PLAT-11' } } };
  const out = await twg.panelClassifyWithGraph({ context, answers: { role: 'provider' } });
  assert.equal(out.status, 'ok');
  assert.equal(out.label, 'HIGH-RISK');
  assert.equal(out.dutyCount, 1);
  assert.match(out.summary, /1 related work item and 1 comment/);
  assert.ok(!JSON.stringify(out).includes('HR makes the final decision'), 'context text is not sent back to the panel');

  state.graph = { jiraWorkItemHierarchy: edges(), jiraWorkItemComments: edges(), jiraWorkItemGoals: edges(), jiraWorkItemDevelopmentArtifacts: edges() };
  const open = await twg.panelClassifyWithGraph({ context });
  assert.equal(open.status, 'needs_input');
  assert.equal(open.question, 'Do you build it?');

  const none = await twg.panelClassifyWithGraph({ context: { cloudId: CLOUD } });
  assert.equal(none.status, 'error');
});

test('connector connection events are stored for later publishing', async () => {
  await twg.onConnectionChange({ action: 'CREATED', connectionId: 'conn-9' });
  assert.deepEqual(state.kv['twg-connections'], ['conn-9']);
  await twg.onConnectionChange({ action: 'DELETED', connectionId: 'conn-9' });
  assert.deepEqual(state.kv['twg-connections'], []);
});
