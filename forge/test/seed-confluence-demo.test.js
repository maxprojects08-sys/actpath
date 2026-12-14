import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PAGES, siteHost, storageFor } from '../scripts/seed-confluence-demo.mjs';
import { describe, storageToText } from '../src/text.js';

test('every demo page turns into readable text for the classifier, with its overview first', () => {
  for (const page of PAGES) {
    const text = describe(page.title, storageToText(storageFor(page)));
    assert.ok(text.includes(page.title), page.title);
    assert.ok(text.includes(page.sections.Overview), page.title);
    assert.ok(page.expect.length > 5);
  }
});

test('storage markup escapes text and the site must be an Atlassian cloud host', () => {
  assert.equal(storageFor({ sections: { 'A & B': 'x < y' } }), '<h2>A &amp; B</h2><p>x &lt; y</p>');
  assert.equal(siteHost('https://demo.atlassian.net/wiki'), 'demo.atlassian.net');
  assert.throws(() => siteHost('example.com'), /atlassian\.net/);
});
