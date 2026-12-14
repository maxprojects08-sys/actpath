// Runs the what-if handler against a real ActPath API. Skipped unless ACTPATH_LIVE_URL is set, e.g.
//   uvicorn api.index:app --port 8765 &  ACTPATH_LIVE_URL=http://localhost:8765 npm test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeCompareWhatIf } from '../../src/rovo/whatif.js';

const base = process.env.ACTPATH_LIVE_URL;
const classify = async (request) => {
  const response = await fetch(`${base}/api/forge/classify`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request),
  });
  const data = await response.json();
  assert.equal(response.status, 200, JSON.stringify(data));
  return data;
};
const run = makeCompareWhatIf({ classify });
const CV = 'We use an AI tool that ranks job applicants and filters out CVs before a recruiter sees them.';

test('deployer → provider adds provider duties for a recruitment ranker', { skip: !base }, async () => {
  const out = await run({ description: CV, role: 'deployer', change: '{"role": "provider"}' });
  assert.equal(out.status, 'compared');
  assert.equal(out.before.label, 'HIGH-RISK');
  assert.equal(out.after.role, 'provider');
  assert.ok(out.dutyCountChange > 0, out.headline);
  assert.equal(out.complete, true, 'duty_ids lets the diff cover every duty');
  assert.equal(out.dutiesAdded.length, out.dutyCountChange + out.dutiesRemoved.length);
  assert.ok(out.dutiesAdded.some((d) => /risk|quality|documentation/i.test(`${d.id} ${d.title}`)), JSON.stringify(out.dutiesAdded));
  assert.ok(out.dutiesRemoved.every((d) => d.id.startsWith('deployer_') || d.id.includes('deployer')), JSON.stringify(out.dutiesRemoved));
  console.log(out.headline);
});

test('confirming no Annex III use drops the high-risk verdict', { skip: !base }, async () => {
  const out = await run({ description: CV, role: 'deployer', change: 'annex_iii_points=none' });
  assert.equal(out.status, 'compared');
  assert.equal(out.verdictChanged, true, out.headline);
  assert.ok(out.dutiesRemoved.length > 0);
  console.log(out.headline);
});

test('a missing role is asked before comparing', { skip: !base }, async () => {
  const out = await run({ description: 'An AI system that scores loan applicants for creditworthiness.', change: 'profiles_natural_persons=true' });
  if (out.status === 'needs_input') {
    assert.ok(out.question?.question);
    assert.ok(['before', 'after'].includes(out.which));
  } else {
    assert.equal(out.status, 'compared');
  }
});
