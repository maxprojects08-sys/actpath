import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { importBundled } from './support/bundle.js';

const fixture = (name) => JSON.parse(readFileSync(new URL(`./fixtures/${name}.json`, import.meta.url)));
const { bylineFor, bylineProperties, savePageResult, PAGE_PROPERTY_KEY } = await importBundled('src/confluenceSave.js', {
  '@forge/api': new URL('./support/forge-api-mock.js', import.meta.url).pathname,
});

/** A fake Confluence: records every call and answers from a small in-memory page. */
function fakeConfluence({ property = null, labels = [] } = {}) {
  const calls = [];
  const state = { property, labels: [...labels] };
  const respond = (status, data) => ({ ok: status < 300, status, json: async () => data });
  const request = async (path, init = {}) => {
    const method = init.method ?? 'GET';
    calls.push({ method, path, body: init.body ? JSON.parse(init.body) : undefined });
    if (method === 'GET' && path.includes('/properties?key=')) return respond(200, { results: state.property ? [state.property] : [] });
    if (method === 'POST' && path.endsWith('/properties')) { state.property = { id: '77', version: { number: 1 }, value: JSON.parse(init.body).value }; return respond(200, state.property); }
    if (method === 'PUT' && path.includes('/properties/')) return respond(200, {});
    if (method === 'GET' && path.includes('/labels')) return respond(200, { results: state.labels.map((name) => ({ name })) });
    if (method === 'DELETE') return respond(204, null);
    if (method === 'POST' && path.endsWith('/label')) return respond(200, {});
    return respond(500, null);
  };
  return { calls, request, state };
}

test('the property key is valid for confluence:contentProperty (letters, digits, underscores)', () => {
  assert.match(PAGE_PROPERTY_KEY, /^[A-Za-z0-9_]+$/);
});

test('saving creates the property, adds the verdict label and returns the CQL to find it', async () => {
  const fake = fakeConfluence({ labels: ['design'] });
  const saved = await savePageResult({ id: '123', title: 'CV ranking' }, fixture('classified-high-risk'), { role: 'deployer' }, fake.request);
  assert.equal(saved.label, 'aiact-high-risk');
  assert.equal(saved.cql, 'actpathRisk = "HIGH-RISK"');
  assert.equal(saved.byline.title, 'AI Act: High-risk');
  const post = fake.calls.find((c) => c.method === 'POST' && c.path.endsWith('/properties'));
  assert.equal(post.body.key, PAGE_PROPERTY_KEY);
  assert.equal(post.body.value.riskLabel, 'HIGH-RISK');
  assert.equal(post.body.value.pageTitle, 'CV ranking');
  assert.deepEqual(fake.calls.find((c) => c.path.endsWith('/label') && c.method === 'POST').body, [{ prefix: 'global', name: 'aiact-high-risk' }]);
  assert.equal(fake.calls.filter((c) => c.method === 'DELETE').length, 0);
});

test('saving again bumps the property version and replaces an older aiact label', async () => {
  const fake = fakeConfluence({ property: { id: '9', version: { number: 3 }, value: { riskLabel: 'MINIMAL' } }, labels: ['aiact-minimal', 'design'] });
  await savePageResult({ id: '123', title: 'CV ranking' }, fixture('classified-high-risk'), {}, fake.request);
  const put = fake.calls.find((c) => c.method === 'PUT');
  assert.match(put.path, /\/properties\/9$/);
  assert.equal(put.body.version.number, 4);
  const del = fake.calls.filter((c) => c.method === 'DELETE');
  assert.equal(del.length, 1);
  assert.match(del[0].path, /name=aiact-minimal/);
});

test('a result that still needs an answer cannot be saved', async () => {
  const fake = fakeConfluence();
  await assert.rejects(savePageResult({ id: '123' }, fixture('needs-input-role'), {}, fake.request), /Answer the open question/);
  assert.equal(fake.calls.length, 0);
});

test('the byline shows the saved verdict and falls back to the default title on any failure', async () => {
  assert.equal(bylineFor(null).title, 'EU AI Act check');
  const fake = fakeConfluence({ property: { id: '9', version: { number: 1 }, value: { riskLabel: 'TRANSPARENCY', plainLabel: 'Transparency obligations', nextDeadline: '2026-08-02' } } });
  const props = await bylineProperties({ extension: { content: { id: '5' } } }, fake.request);
  assert.equal(props.title, 'AI Act: Transparency duties');
  assert.match(props.tooltip, /2026-08-02/);
  const broken = await bylineProperties({ extension: { content: { id: '5' } } }, async () => { throw new Error('down'); });
  assert.equal(broken.title, 'EU AI Act check');
  assert.equal((await bylineProperties({}, fake.request)).title, 'EU AI Act check');
});

test('the register finds labelled pages with CQL and reads each saved result', async () => {
  const { classifiedPagesCql, listClassifiedPages } = await importBundled('src/confluenceSave.js', {
    '@forge/api': new URL('./support/forge-api-mock.js', import.meta.url).pathname,
  });
  assert.equal(classifiedPagesCql('high-risk'), 'type = page AND label IN ("aiact-high-risk") ORDER BY lastmodified DESC');
  assert.match(classifiedPagesCql(), /"aiact-prohibited", "aiact-high-risk", "aiact-transparency", "aiact-gpai", "aiact-not-high-risk", "aiact-minimal"/);
  assert.throws(() => classifiedPagesCql('RISKY'), /riskLabel must be one of/);
  const calls = [];
  const request = async (path) => {
    calls.push(path);
    if (path.includes('/rest/api/search')) {
      return { ok: true, status: 200, json: async () => ({ results: [
        { content: { id: '11', title: 'CV ranking', _links: { webui: '/spaces/HR/pages/11' } } },
        { content: { id: '12', title: 'Chatbot', _links: { webui: '/spaces/CS/pages/12' } } },
      ] }) };
    }
    const id = /pages\/(\d+)\/properties/.exec(path)[1];
    const value = id === '11' ? { riskLabel: 'HIGH-RISK', role: 'deployer', nextDeadline: '2027-12-02' } : { riskLabel: 'TRANSPARENCY' };
    return { ok: true, status: 200, json: async () => ({ results: [{ id: 'p', version: { number: 1 }, value }] }) };
  };
  const out = await listClassifiedPages({}, request);
  assert.equal(out.total, 2);
  assert.deepEqual(out.counts, { 'HIGH-RISK': 1, TRANSPARENCY: 1 });
  assert.equal(out.pages[0].url, '/wiki/spaces/HR/pages/11');
  assert.equal(out.pages[0].nextDeadline, '2027-12-02');
  assert.match(calls[0], /cql=type%20%3D%20page/);
});
