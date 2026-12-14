import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  MAX_CONTEXT_CHARS,
  TeamworkGraphError,
  connectionNodes,
  contextSources,
  customQueryObjects,
  describeWithContext,
  gatherWorkItemContext,
  ACTPATH_MAX_CHARS,
  MAX_ITEMS_PER_SOURCE,
  plainText,
  runQuery,
  summariseUsed,
  workItemAri,
} from '../src/twg/context.js';
import { PAGE_SIZE, PERSISTED_QUERIES, READ_SCOPES } from '../src/twg/queries.js';

const CLOUD = 'a436116f-02ce-4520-8fbb-7301462a1674';
const ARI = `ari:cloud:jira:${CLOUD}:issue/10042`;

const response = (body, { ok = true, status = 200 } = {}) => ({ ok, status, json: async () => body });
const edges = (...nodes) => ({ edges: nodes.map((node) => ({ node })), pageInfo: { hasNextPage: false, endCursor: null } });

/** A fake Teamwork Graph that answers by root field, like the real endpoint. */
function fakeGraph(byField, calls = []) {
  return async (query, variables) => {
    calls.push({ query, variables });
    const field = Object.keys(byField).find((f) => query.includes(`${f}(`));
    if (!field) return response({ data: null, errors: [{ message: 'Unknown field' }] });
    const answer = byField[field];
    if (answer instanceof Error) throw answer;
    if (answer?.http) return response({}, { ok: false, status: answer.http });
    return response({ data: { [field]: answer } });
  };
}

test('workItemAri builds a Jira issue ARI and rejects keys or bad cloud ids', () => {
  assert.equal(workItemAri(CLOUD, '10042'), ARI);
  assert.equal(workItemAri(CLOUD, 10042), ARI);
  assert.throws(() => workItemAri(CLOUD, 'AI-12'), TeamworkGraphError);
  assert.throws(() => workItemAri('not-a-cloud', '10042'), TeamworkGraphError);
  assert.throws(() => workItemAri(undefined, '10042'), TeamworkGraphError);
});

test('runQuery returns data, keeps partial data, and throws on HTTP or total GraphQL failure', async () => {
  assert.deepEqual(await runQuery(async () => response({ data: { a: 1 } }), 'q', {}), { a: 1 });
  assert.deepEqual(
    await runQuery(async () => response({ data: { a: 1, b: null }, errors: [{ message: 'b failed' }] }), 'q', {}),
    { a: 1, b: null },
  );
  await assert.rejects(runQuery(async () => response({}, { ok: false, status: 403 }), 'q', {}), /HTTP 403/);
  await assert.rejects(
    runQuery(async () => response({ data: { a: null }, errors: [{ message: 'Scope missing', extensions: { errorType: 'FORBIDDEN' } }] }), 'q', {}),
    (error) => error instanceof TeamworkGraphError && error.code === 'FORBIDDEN' && /Scope missing/.test(error.message),
  );
});

test('connectionNodes filters union members by typename', () => {
  const conn = edges({ __typename: 'ExternalPullRequest', id: 'pr' }, { __typename: 'ExternalRepository', id: 'repo' }, null);
  assert.deepEqual(connectionNodes(conn, ['ExternalPullRequest']).map((n) => n.id), ['pr']);
  assert.equal(connectionNodes(conn).length, 2);
  assert.deepEqual(connectionNodes(undefined, ['X']), []);
});

test('customQueryObjects reads single and list column values', () => {
  const conn = {
    edges: [
      { node: { columns: [{ key: 'page', value: { __typename: 'CypherQueryResultNode', id: '1', data: { __typename: 'ConfluencePage', title: 'Spec' } } }] } },
      { node: { columns: [{ key: 'pages', value: { __typename: 'CypherQueryResultListNode', nodes: [
        { id: '2', data: { __typename: 'ConfluencePage', title: 'DPIA' } },
        { id: '3', data: null },
      ] } }] } },
      { node: { columns: [{ key: 'n', value: { __typename: 'CypherQueryResultIntObject', value: 3 } }] } },
    ],
  };
  assert.deepEqual(customQueryObjects(conn).map((o) => o.title), ['Spec', 'DPIA']);
});

test('every curated query asks for at most the page size cap and uses the work item ARI', () => {
  for (const source of contextSources()) {
    const vars = source.variables(ARI);
    assert.equal(vars.id, ARI, source.id);
    assert.ok(vars.first <= PAGE_SIZE, source.id);
    assert.ok(source.query.includes(`${source.field}(`), source.id);
    assert.ok(!/cypherQuery\(/.test(source.query), 'raw Cypher is not available to new apps');
  }
});

test('persisted queries are only run when their key is configured, with the ARI as a parameter', () => {
  assert.equal(contextSources().some((s) => s.id === 'linkedConfluencePages'), false);
  const sources = contextSources({ linkedConfluencePages: 'key-123' });
  const persisted = sources.find((s) => s.id === 'linkedConfluencePages');
  assert.deepEqual(persisted.variables(ARI), { queryKey: 'key-123', queryParams: { workItemAri: ARI }, first: PAGE_SIZE });
  for (const q of PERSISTED_QUERIES) {
    for (const param of q.paramsSchema) assert.ok(q.cypher.includes(`$${param.name}`), `${q.id} uses $${param.name}`);
    assert.match(q.envVar, /^[A-Z][A-Z0-9_]+$/);
  }
});

test('scopes cover every object type the queries read', () => {
  const needs = {
    JiraWorkItem: 'read:graph:issue:jira',
    JiraWorkItemComment: 'read:graph:issue-comment:jira',
    AtlassianGoal: 'read:graph:goal:atlassian',
    ExternalPullRequest: 'read:graph:pull-request:external',
    ExternalRepository: 'read:graph:repository:external',
    ConfluencePage: 'read:graph:page:confluence',
  };
  const allQueries = contextSources({ linkedConfluencePages: 'k' }).map((s) => s.query).join('\n');
  for (const [type, scope] of Object.entries(needs)) {
    assert.ok(allQueries.includes(`on ${type}`), `${type} is queried`);
    assert.ok(READ_SCOPES.includes(scope), `${scope} is declared`);
  }
});

test('gatherWorkItemContext reads every source, skips the item itself, and isolates failures', async () => {
  const calls = [];
  const request = fakeGraph({
    jiraWorkItemHierarchy: edges(
      { __typename: 'JiraWorkItem', key: 'AI-1', summary: 'Hiring assistant epic', description: 'Rank job applicants for recruiters' },
      { __typename: 'JiraWorkItem', key: 'AI-12', summary: 'self' },
    ),
    jiraWorkItemComments: edges(
      { __typename: 'JiraWorkItemComment', id: 'c1', content: 'The recruiter always takes the final decision.' },
      { __typename: 'JiraWorkItemComment', id: 'c2', content: '   ' },
    ),
    jiraWorkItemGoals: new Error('network down'),
    jiraWorkItemDevelopmentArtifacts: { http: 403 },
    customQuery: { edges: [{ node: { columns: [{ key: 'page', value: { __typename: 'CypherQueryResultNode', data: { __typename: 'ConfluencePage', title: 'CV screening model spec', webUrl: 'https://x.atlassian.net/wiki/1' } } }] } }] },
  }, calls);
  const ctx = await gatherWorkItemContext({ request, ari: ARI, queryKeys: { linkedConfluencePages: 'k' }, skipRefs: ['AI-12'] });
  const byId = Object.fromEntries(ctx.sources.map((s) => [s.id, s]));
  assert.equal(calls.length, 5);
  assert.deepEqual(byId.relatedWorkItems.items.map((i) => i.ref), ['AI-1']);
  assert.equal(byId.comments.items.length, 1);
  assert.equal(byId.goals.status, 'error');
  assert.match(byId.goals.error, /network down/);
  assert.equal(byId.pullRequests.status, 'error');
  assert.equal(byId.linkedConfluencePages.status, 'ok');
  assert.equal(byId.linkedConfluencePages.items[0].url, 'https://x.atlassian.net/wiki/1');
});

test('an empty result (what a missing scope looks like) is reported as empty, not ok', async () => {
  const request = fakeGraph({
    jiraWorkItemHierarchy: edges(),
    jiraWorkItemComments: edges(),
    jiraWorkItemGoals: edges(),
    jiraWorkItemDevelopmentArtifacts: edges(),
  });
  const ctx = await gatherWorkItemContext({ request, ari: ARI });
  assert.ok(ctx.sources.every((s) => s.status === 'empty'));
  const { description, used } = describeWithContext('Base text', ctx);
  assert.equal(description, 'Base text');
  assert.deepEqual(used, []);
  assert.match(summariseUsed(used), /No extra context/);
});

test('gatherWorkItemContext needs a request function', async () => {
  await assert.rejects(gatherWorkItemContext({ ari: ARI }), TeamworkGraphError);
});

test('describeWithContext appends a marked block, respects the budget and reports what it used', () => {
  const ctx = {
    sources: [
      { id: 'comments', label: 'Comments', status: 'ok', items: [
        { ref: 'c1', text: 'The recruiter takes the final decision.' },
        { ref: 'c2', text: 'x'.repeat(500) },
      ] },
      { id: 'goals', label: 'Goals', status: 'error', items: [] },
      { id: 'relatedWorkItems', label: 'Related work items', status: 'ok', items: [{ ref: 'AI-1', text: 'Hiring epic' }] },
    ],
  };
  const full = describeWithContext('We rank job applicants.', ctx);
  assert.ok(full.description.startsWith('We rank job applicants.\n\nContext from Teamwork Graph'));
  assert.ok(full.description.includes('- Comments: The recruiter takes the final decision.'));
  assert.deepEqual(full.used.map((u) => [u.id, u.count]), [['comments', 2], ['relatedWorkItems', 1]]);

  const tight = describeWithContext('Base', ctx, { maxChars: 100 });
  assert.deepEqual(tight.used.map((u) => [u.id, u.count]), [['comments', 1], ['relatedWorkItems', 1]]);
  const block = tight.description.slice('Base\n\n'.length).split('\n').slice(1).join('\n');
  assert.ok(block.length <= 100);
  assert.ok(MAX_CONTEXT_CHARS + 4000 <= 10000, 'base text keeps at least 4,000 characters of the 10,000 ActPath accepts');
});

test('summariseUsed writes a readable sentence', () => {
  assert.equal(
    summariseUsed([{ id: 'comments', label: 'Comments', count: 3 }, { id: 'relatedWorkItems', label: 'Related work items', count: 1 }, { id: 'linkedConfluencePages', label: 'Linked Confluence pages', count: 1 }]),
    'Used 3 comments, 1 related work item and 1 linked Confluence page from Teamwork Graph.',
  );
  assert.equal(summariseUsed([{ id: 'goals', label: 'Goals', count: 2 }]), 'Used 2 goals from Teamwork Graph.');
});

test('runQuery gives up after the time limit so graph context never stalls the classification', async () => {
  const never = () => new Promise(() => {});
  await assert.rejects(runQuery(never, 'q', {}, { timeoutMs: 20 }), (e) => e.code === 'TIMEOUT');
});

test('plainText reads strings, ADF trees and ADF serialised as JSON', () => {
  const adf = { type: 'doc', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'A recruiter' }, { type: 'text', text: 'decides.' }] }] };
  assert.equal(plainText('plain'), 'plain');
  assert.equal(plainText(adf), 'A recruiter decides.');
  assert.equal(plainText(JSON.stringify(adf)), 'A recruiter decides.');
  assert.equal(plainText(null), '');
});

test('one busy source cannot crowd out the others', () => {
  const many = Array.from({ length: 25 }, (_, i) => ({ ref: `AI-${i}`, text: `Linked item ${i}` }));
  const ctx = { sources: [
    { id: 'relatedWorkItems', label: 'Related work items', status: 'ok', items: many },
    { id: 'comments', label: 'Comments', status: 'ok', items: [{ ref: 'c1', text: 'A person decides.' }] },
  ] };
  const { used } = describeWithContext('Base', ctx);
  assert.deepEqual(used.map((u) => [u.id, u.count]), [['relatedWorkItems', MAX_ITEMS_PER_SOURCE], ['comments', 1]]);
});

test('context never claims text ActPath would cut off', () => {
  const ctx = { sources: [{ id: 'comments', label: 'Comments', status: 'ok', items: [{ ref: 'c1', text: 'A person decides.' }] }] };
  const longBase = 'x'.repeat(ACTPATH_MAX_CHARS - 20);
  const { description, used } = describeWithContext(longBase, ctx);
  assert.equal(description, longBase);
  assert.deepEqual(used, []);
  const roomy = describeWithContext('x'.repeat(5000), ctx);
  assert.ok(roomy.description.length <= ACTPATH_MAX_CHARS);
  assert.equal(roomy.used.length, 1);
});
