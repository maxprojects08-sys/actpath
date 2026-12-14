// classify() caches answers in app storage by a hash of the request, so the panel, save and byline reuse them.
import { test, mock } from 'node:test';
import assert from 'node:assert/strict';

let posts = 0;
let answer = () => ({ status: 'classified', verdict: { label: 'MINIMAL' } });
mock.module('@forge/api', {
  defaultExport: {},
  namedExports: {
    route: (s) => s.join(''),
    fetch: async () => {
      posts += 1;
      const body = answer();
      return { ok: true, status: 200, text: async () => JSON.stringify(body) };
    },
  },
});

const { classify, classifyCacheKey, setClassifyCache, CACHE_TTL_MS } = await import('../src/actpath.js');
const store = new Map();
setClassifyCache({ get: async (k) => store.get(k), set: async (k, v) => { store.set(k, v); } });

test('the same request is answered from the cache; a different one, a fresh one or an expired one is not', async () => {
  posts = 0; store.clear();
  const request = { description: 'A chatbot answers customers.', answers: { role: 'deployer', a: 1 } };
  await classify(request, { now: 1000 });
  await classify({ answers: { a: 1, role: 'deployer' }, description: 'A chatbot answers customers.' }, { now: 2000 });
  assert.equal(posts, 1, 'key order does not matter');
  await classify({ ...request, answers: { role: 'provider' } }, { now: 2000 });
  assert.equal(posts, 2, 'different answers are a different question');
  await classify(request, { now: 3000, fresh: true });
  assert.equal(posts, 3, '"Check again" skips the cache');
  await classify(request, { now: 3000 + CACHE_TTL_MS + 1 });
  assert.equal(posts, 4, 'entries expire');
  assert.ok([...store.keys()].every((k) => /^classify:v1:[0-9a-f]{64}$/.test(k)), 'only a hash of the text is stored as the key');
  assert.notEqual(classifyCacheKey({ answers: { x: 1 } }), classifyCacheKey({ answers: { x: 2 } }));
});

test('errors and unknown answers are not cached, and a broken store never breaks a check', async () => {
  posts = 0; store.clear();
  answer = () => ({ status: 'weird' });
  await classify({ description: 'x' }, { now: 1 });
  assert.equal(store.size, 0);
  answer = () => ({ status: 'classified', verdict: { label: 'MINIMAL' } });
  setClassifyCache({ get: async () => { throw new Error('down'); }, set: async () => { throw new Error('down'); } });
  const out = await classify({ description: 'y' }, { now: 1 });
  assert.equal(out.status, 'classified');
});
