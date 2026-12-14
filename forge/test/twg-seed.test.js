import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DEMO, LABEL, adf, siteHost } from '../scripts/seed-twg-demo.mjs';

test('the demo story alone never mentions people or hiring, so the graph context has to supply it', () => {
  const story = `${DEMO.story.summary} ${DEMO.story.description}`.toLowerCase();
  for (const word of ['hire', 'hiring', 'job', 'applicant', 'candidate', 'recruit', 'hr ', 'cv']) assert.ok(!story.includes(word), word);
  assert.match(DEMO.epic.description, /ranks job applicants/);
  assert.match(DEMO.comment, /final decision/);
  assert.equal(LABEL, 'actpath-demo');
});

test('seed helpers build ADF and only accept Atlassian Cloud hosts', () => {
  assert.deepEqual(adf('Hi').content[0].content[0], { type: 'text', text: 'Hi' });
  assert.equal(siteHost('https://acme.atlassian.net/wiki'), 'acme.atlassian.net');
  assert.throws(() => siteHost('evil.example.com'), /atlassian\.net/);
});
