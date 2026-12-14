import { test } from 'node:test';
import assert from 'node:assert/strict';
import { adfToText, describe, storageToText } from '../src/text.js';

test('adfToText flattens paragraphs, lists, mentions and breaks', () => {
  const doc = {
    type: 'doc', version: 1, content: [
      { type: 'heading', attrs: { level: 2 }, content: [{ type: 'text', text: 'CV ranker' }] },
      { type: 'paragraph', content: [
        { type: 'text', text: 'Owner ' }, { type: 'mention', attrs: { text: '@Ana' } },
        { type: 'hardBreak' }, { type: 'text', text: 'ranks job applicants', marks: [{ type: 'strong' }] },
      ] },
      { type: 'bulletList', content: [
        { type: 'listItem', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'scores CVs' }] }] },
        { type: 'listItem', content: [{ type: 'paragraph', content: [{ type: 'status', attrs: { text: 'DRAFT' } }] }] },
      ] },
    ],
  };
  assert.equal(adfToText(doc), 'CV ranker\nOwner @person\nranks job applicants\nscores CVs\n\nDRAFT');
});

test('adfToText joins table cells and keeps links', () => {
  const doc = { type: 'doc', content: [{ type: 'table', content: [
    { type: 'tableRow', content: [
      { type: 'tableCell', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Purpose' }] }] },
      { type: 'tableCell', content: [{ type: 'paragraph', content: [{ type: 'inlineCard', attrs: { url: 'https://x.test' } }] }] },
    ] },
  ] }] };
  assert.equal(adfToText(doc), 'Purpose\n| https://x.test');
});

test('adfToText handles empty and string input', () => {
  assert.equal(adfToText(null), '');
  assert.equal(adfToText(undefined), '');
  assert.equal(adfToText('plain'), 'plain');
  assert.equal(adfToText({ type: 'doc', content: [] }), '');
});

test('storageToText strips markup, code macros and decodes entities', () => {
  const xhtml = '<h1>Chatbot</h1><p>Answers customers&nbsp;&amp; detects emotion&#39;s tone&#x2019;</p>'
    + '<ac:structured-macro ac:name="code"><ac:plain-text-body><![CDATA[secret()]]></ac:plain-text-body></ac:structured-macro>'
    + '<ul><li>one</li><li>two<br/>lines</li></ul><table><tr><td>a</td><td>b</td></tr></table><script>x()</script>';
  const text = storageToText(xhtml);
  assert.equal(text.includes('secret'), false);
  assert.equal(text.includes('x()'), false);
  assert.match(text, /^Chatbot\nAnswers customers & detects emotion's tone’\n/);
  assert.match(text, /one\ntwo\nlines/);
  assert.match(text, /a \| b \|/);
  assert.equal(storageToText(''), '');
  assert.equal(storageToText('&unknown;'), '&unknown;');
});

test('describe joins title and body and caps the length', () => {
  assert.equal(describe('Title', 'Body'), 'Title\n\nBody');
  assert.equal(describe('Title', '  '), 'Title');
  assert.equal(describe('', 'Body'), 'Body');
  const long = describe('T', 'b'.repeat(20000));
  assert.equal(long.length, 9001);
  assert.ok(long.endsWith('…'));
});
