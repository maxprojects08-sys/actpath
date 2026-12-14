import { test } from 'node:test';
import assert from 'node:assert/strict';
import { appIdFromManifest, registrationRequests } from '../scripts/register-twg-queries.mjs';

const APP = 'ari:cloud:ecosystem::app/3f1d2c4b-1111-4222-8333-944455556666';

test('appIdFromManifest reads a registered id and refuses the placeholder', () => {
  assert.equal(appIdFromManifest(`app:\n  id: ${APP}\n`), APP);
  assert.throws(() => appIdFromManifest('app:\n  id: ari:cloud:ecosystem::app/00000000-0000-0000-0000-000000000000\n'), /placeholder/);
  assert.throws(() => appIdFromManifest('modules: {}'), /forge register/);
});

test('registrationRequests targets the site gateway with the documented body', () => {
  const [r] = registrationRequests('https://acme.atlassian.net/wiki', APP);
  assert.equal(r.url, 'https://acme.atlassian.net/gateway/api/twg/cypher-queries');
  assert.deepEqual(Object.keys(r.body), ['appId', 'name', 'cypher', 'paramsSchema']);
  assert.equal(r.body.appId, APP);
  assert.throws(() => registrationRequests('evil.example.com', APP), /atlassian\.net/);
  assert.throws(() => registrationRequests(undefined, APP), /--site/);
});

test('persisted queries use only directed relationships (the registry refuses undirected ones)', async () => {
  const { PERSISTED_QUERIES } = await import('../src/twg/queries.js');
  for (const q of PERSISTED_QUERIES) {
    assert.doesNotMatch(q.cypher, /\]-\(/, `${q.id} has an undirected relationship`);
    assert.doesNotMatch(q.cypher, /\)-\[[^\]]*\]-\(/, `${q.id} has an undirected relationship`);
  }
});
