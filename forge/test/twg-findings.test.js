import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FindingError,
  OBJECT_TYPE,
  connectionIds,
  findingDocument,
  findingId,
  findingText,
  publishFinding,
  recordConnectionChange,
  withdrawFinding,
} from '../src/twg/findings.js';

const NOW = new Date('2026-12-14T10:00:00Z');
const ISSUE = { key: 'AI-12', summary: 'Rank job applicants', url: 'https://example.atlassian.net/browse/AI-12' };

const RESULT = {
  status: 'classified',
  system: { role: 'deployer', annex_iii_points: [{ point_code: '4(a)', title: 'Recruitment and selection' }] },
  verdict: {
    label: 'HIGH-RISK',
    plain_label: 'High-risk AI system',
    why: 'Annex III point 4(a) covers analysing and filtering job applications.',
    legal_basis: ['Article 6(2)', 'Annex III point 4(a)'],
    verified: true,
  },
  duties: [
    { id: 'ai_literacy', title: 'Help your staff understand the AI they use', article: 'Article 4(1)', applies_from: '2025-02-02', in_force: true, eurlex_url: 'https://eur-lex.europa.eu/#art_4' },
    { id: 'deployer_use_as_instructed', title: 'Use the system as its instructions say', article: 'Article 26(1)', applies_from: '2027-12-02', in_force: false },
  ],
  duty_count: 2,
  next_deadline: { date: '2027-12-02', days: 353, duty_count: 1 },
  provenance: { graph_version: 'v20', as_of: '2026-12-14', verified_claims: 3, total_claims: 3 },
  disclaimer: 'This screening is legal information, not legal advice.',
};

function memoryStore(initial = {}) {
  const data = { ...initial };
  return { data, get: async (k) => data[k], set: async (k, v) => { data[k] = v; } };
}

function fakeGraphClient(answer = (req) => ({ success: true, results: { accepted: req.objects.map(() => ({})) } })) {
  const calls = { setObjects: [], deleteObjectsByExternalId: [] };
  return {
    calls,
    setObjects: async (req) => { calls.setObjects.push(req); return answer(req); },
    deleteObjectsByExternalId: async (req) => { calls.deleteObjectsByExternalId.push(req); return { success: true }; },
  };
}

test('findingId is stable per work item and validates the key', () => {
  assert.equal(findingId('ai-12'), 'actpath-eu-ai-act-AI-12');
  assert.throws(() => findingId('not a key'), FindingError);
  assert.throws(() => findingId(undefined), FindingError);
});

test('findingDocument matches the connector atlassian:document shape', () => {
  const doc = findingDocument(RESULT, ISSUE, { now: NOW });
  for (const field of ['schemaVersion', 'id', 'updateSequenceNumber', 'displayName', 'url', 'createdAt', 'lastUpdatedAt', 'permissions', OBJECT_TYPE]) {
    assert.ok(doc[field] !== undefined, `${field} is set`);
  }
  assert.equal(doc.id, 'actpath-eu-ai-act-AI-12');
  assert.equal(doc.displayName, 'EU AI Act: AI-12 is HIGH-RISK');
  assert.equal(doc.url, ISSUE.url);
  assert.equal(doc.updateSequenceNumber, NOW.getTime());
  assert.deepEqual(doc.associations.set, [{ associationType: 'issueIdOrKeys', values: ['AI-12'] }]);
  assert.equal(doc.associations.lastUpdatedAt, NOW.toISOString());
  assert.deepEqual(doc.permissions, [{ accessControls: [{ principals: [{ type: 'ATLASSIAN_WORKSPACE' }] }] }]);
  const body = doc[OBJECT_TYPE];
  assert.equal(body.content.mimeType, 'text/plain');
  assert.equal(body.type.category, 'DOCUMENT');
  assert.deepEqual(body.labels, ['actpath', 'eu-ai-act', 'ai-act-high-risk']);
});

test('findingText carries the verdict, duties with articles and dates, provenance and the disclaimer', () => {
  const text = findingText(RESULT, ISSUE);
  assert.match(text, /^EU AI Act screening of Jira work item AI-12\n/);
  assert.doesNotMatch(text, /Rank job applicants/, 'the work item summary is never copied into the site-wide finding');
  assert.match(text, /Verdict: HIGH-RISK \(High-risk AI system\)/);
  assert.match(text, /Annex III 4\(a\) \(Recruitment and selection\)/);
  assert.match(text, /Article 4\(1\), in force since 2025-02-02 — https:\/\/eur-lex/);
  assert.match(text, /Article 26\(1\), applies from 2027-12-02/);
  assert.match(text, /3\/3 claims re-verified/);
  assert.match(text, /not legal advice/);
});

test('findingDocument refuses unfinished classifications and missing URLs', () => {
  assert.throws(() => findingDocument({ ...RESULT, status: 'needs_input', verdict: null }, ISSUE), /Answer the open question/);
  assert.throws(() => findingDocument(RESULT, { ...ISSUE, url: undefined }), /URL/);
  assert.throws(() => findingDocument(RESULT, { ...ISSUE, url: 'http://insecure' }), /URL/);
  assert.throws(() => findingDocument(RESULT, { ...ISSUE, restricted: true }), /issue security level/);
  assert.doesNotMatch(JSON.stringify(findingDocument(RESULT, ISSUE, { now: NOW })), /Rank job applicants/);
});

test('connection changes are recorded, deduplicated and removed', async () => {
  const store = memoryStore();
  assert.deepEqual(await connectionIds(store), []);
  await recordConnectionChange(store, { action: 'CREATED', connectionId: 'c1' });
  await recordConnectionChange(store, { action: 'UPDATED', connectionId: 'c1' });
  await recordConnectionChange(store, { action: 'CREATED', connectionId: 'c2' });
  assert.deepEqual(await connectionIds(store), ['c1', 'c2']);
  const outcome = await recordConnectionChange(store, { action: 'DELETED', connectionId: 'c1' });
  assert.deepEqual(outcome, { action: 'DELETED', connectionId: 'c1', connections: 1 });
  await assert.rejects(recordConnectionChange(store, { action: 'CREATED' }), FindingError);
  await assert.rejects(recordConnectionChange(store, { action: 'RENAMED', connectionId: 'c3' }), /Unknown connection action/);
});

test('publishFinding is a no-op with a clear reason when no admin connected the connector', async () => {
  const graph = fakeGraphClient();
  const outcome = await publishFinding({ graph, store: memoryStore(), result: RESULT, issue: ISSUE, now: NOW });
  assert.equal(outcome.published, false);
  assert.equal(outcome.reason, 'not_connected');
  assert.equal(graph.calls.setObjects.length, 0);
});

test('publishFinding writes the document to every connection', async () => {
  const graph = fakeGraphClient();
  const store = memoryStore({ 'twg-connections': ['c1', 'c2'] });
  const outcome = await publishFinding({ graph, store, result: RESULT, issue: ISSUE, now: NOW });
  assert.equal(outcome.published, true);
  assert.equal(outcome.accepted, 2);
  assert.equal(outcome.objectId, 'actpath-eu-ai-act-AI-12');
  assert.deepEqual(graph.calls.setObjects.map((c) => c.connectionId), ['c1', 'c2']);
  assert.equal(graph.calls.setObjects[0].objects.length, 1);
});

test('publishFinding reports SDK failures and validation rejections', async () => {
  const failing = fakeGraphClient(() => ({ success: false, error: 'Forbidden' }));
  const failed = await publishFinding({ graph: failing, store: memoryStore({ 'twg-connections': ['c1'] }), result: RESULT, issue: ISSUE, now: NOW });
  assert.deepEqual([failed.published, failed.reason], [false, 'Forbidden']);

  const rejecting = fakeGraphClient(() => ({ success: true, results: { accepted: [], rejected: [{ key: {}, errors: [{ key: 'url', message: 'url is invalid' }] }] } }));
  const rejected = await publishFinding({ graph: rejecting, store: memoryStore({ 'twg-connections': ['c1'] }), result: RESULT, issue: ISSUE, now: NOW });
  assert.equal(rejected.published, false);
  assert.deepEqual(rejected.rejected, ['url is invalid']);
  assert.equal(rejected.reason, 'url is invalid');
});

test('withdrawFinding deletes the finding by external id on every connection', async () => {
  const graph = fakeGraphClient();
  const outcome = await withdrawFinding({ graph, store: memoryStore({ 'twg-connections': ['c1'] }), issueKey: 'AI-12' });
  assert.deepEqual(outcome, { withdrawn: true, connections: 1, errors: [] });
  assert.deepEqual(graph.calls.deleteObjectsByExternalId, [{ objectType: OBJECT_TYPE, externalIds: ['actpath-eu-ai-act-AI-12'], connectionId: 'c1' }]);
});

test('withdrawFinding reports SDK failures instead of claiming success', async () => {
  const graph = fakeGraphClient();
  graph.deleteObjectsByExternalId = async () => ({ success: false, error: 'Forbidden' });
  const outcome = await withdrawFinding({ graph, store: memoryStore({ 'twg-connections': ['c1'] }), issueKey: 'AI-12' });
  assert.deepEqual(outcome, { withdrawn: false, connections: 1, errors: ['Forbidden'] });
});
