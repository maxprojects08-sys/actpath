// Renders the real panel code (bundled with esbuild, UI Kit swapped for host elements) against recorded API answers.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import React from 'react';
import TestRenderer, { act } from 'react-test-renderer';
import { importBundled } from './support/bundle.js';

globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const fixture = (name) => JSON.parse(readFileSync(new URL(`./fixtures/${name}.json`, import.meta.url)));
const { PagePanel } = await importBundled('src/frontend/page-panel.jsx');

const textOf = (node) => {
  if (node == null) return '';
  if (typeof node === 'string') return node;
  if (Array.isArray(node)) return node.map(textOf).join(' ');
  return textOf(node.children);
};

async function renderWith(answer) {
  const calls = [];
  globalThis.__invoke = async (key, payload) => {
    calls.push({ key, payload });
    if (key === 'warmUp') return { ok: true };
    if (key === 'pageState') return globalThis.__pageState ?? { ok: true, saved: null };
    if (key === 'savePage') return globalThis.__savePage(payload);
    return typeof answer === 'function' ? answer(payload, calls) : answer;
  };
  let renderer;
  await act(async () => { renderer = TestRenderer.create(React.createElement(PagePanel)); });
  return { renderer, calls, text: () => textOf(renderer.toJSON()) };
}

test('a high-risk page shows the badge, the next date, duties by date and EUR-Lex links', async () => {
  const result = fixture('classified-high-risk');
  const { renderer, calls, text } = await renderWith({ ok: true, pageId: '1', title: 'CV ranking design', result });
  assert.deepEqual(calls.map((c) => c.key).sort(), ['classifyPage', 'pageState', 'warmUp']);
  assert.deepEqual(calls.find((c) => c.key === 'classifyPage').payload, {});
  const badge = renderer.root.findAll((n) => n.type === 'Lozenge' && n.props.testId === 'actpath-risk-badge');
  assert.equal(badge.length, 1);
  assert.equal(badge[0].props.appearance, 'moved');
  assert.equal(textOf(badge[0].children), 'High-risk');
  const page = text();
  assert.match(page, /Page: CV ranking design/);
  assert.match(page, /Next date: 7 duties start on 2 Dec 2027, in 353 days\./);
  assert.match(page, /In force now/);
  assert.match(page, /From 2 Dec 2027/);
  assert.match(page, /Legal information, not legal advice/);
  assert.match(page, /not stored/);
  const links = renderer.root.findAll((n) => n.type === 'Link');
  assert.ok(links.length >= result.duties.length);
  // The phrases ActPath used are folded away until asked for.
  assert.doesNotMatch(page, /from “job applicants”/);
  const show = renderer.root.findAll((n) => n.type === 'Button' && /^Show the \d+ phrases/.test(textOf(n.children)))[0];
  await act(async () => { show.props.onClick(); });
  assert.match(text(), /from “job applicants”/);
  for (const link of links) {
    assert.equal(link.props.openNewTab, true);
    assert.match(link.props.href, /^https:\/\//);
  }
  // Every heading level is set explicitly, for screen-reader navigation.
  for (const h of renderer.root.findAll((n) => n.type === 'Heading')) assert.ok(h.props.as, 'heading without level');
});

test('a missing fact becomes a question; answering resends the facts and shows the verdict', async () => {
  const question = fixture('needs-input-role');
  const answered = fixture('classified-high-risk');
  const { renderer, calls, text } = await renderWith((payload) => ({ ok: true, title: 'CV ranking', result: payload.role ? answered : question }));
  assert.match(text(), /One question before the verdict/);
  const buttons = renderer.root.findAll((n) => n.type === 'Button');
  const deployer = buttons.find((b) => textOf(b.children) === 'We use an AI built by someone else');
  assert.ok(deployer, 'deployer option rendered as a button');
  await act(async () => { await deployer.props.onClick(); });
  const last = calls.filter((c) => c.key === 'classifyPage').at(-1);
  assert.deepEqual(last.payload, { role: 'deployer' });
  assert.match(text(), /High-risk/);
  assert.match(text(), /You told us: Deployer \(you use it\)/);
  const change = renderer.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'Change answers')[0];
  await act(async () => { await change.props.onClick(); });
  assert.deepEqual(calls.filter((c) => c.key === 'classifyPage').at(-1).payload, {});
  assert.match(text(), /One question before the verdict/);
});

test('an empty page shows guidance, not an error', async () => {
  const { renderer, text } = await renderWith({ ok: false, status: 'error', error: 'This page has no text to read.' });
  assert.equal(renderer.root.findAll((n) => typeof n.type === 'string' && n.props?.testId === 'actpath-empty').length, 1);
  assert.match(text(), /nothing to check yet/);
  assert.equal(renderer.root.findAll((n) => n.props?.testId === 'actpath-error').length, 0);
});

test('an API failure shows the message and a working retry', async () => {
  let attempt = 0;
  const { renderer, text } = await renderWith(() => (++attempt === 1
    ? { ok: false, status: 'error', error: 'The ActPath API did not answer in time. Try again in a moment.' }
    : { ok: true, result: fixture('classified-minimal') }));
  assert.match(text(), /did not answer in time/);
  const retry = renderer.root.findAll((n) => n.type === 'SectionMessageAction')[0];
  await act(async () => { await retry.props.onClick(); });
  assert.match(text(), /Minimal risk/);
});

test('a thrown invoke (Forge timeout) is caught and shown as a retryable error', async () => {
  const { text } = await renderWith(() => { throw new Error('Function timed out'); });
  assert.match(text(), /The check took too long/);
  assert.match(text(), /25 seconds/);
  assert.match(text(), /Try again/);
});

test('a missing backend (404) says the service is unavailable, not that Forge timed out, and offers a retry', async () => {
  const { text, renderer } = await renderWith({ ok: false, status: 'error', code: 'api_not_found', retryable: true, error: 'The ActPath service did not answer at its usual address (HTTP 404). It may be redeploying.' });
  assert.match(text(), /The ActPath service is unavailable/);
  assert.match(text(), /HTTP 404/);
  assert.doesNotMatch(text(), /timed out/);
  assert.equal(renderer.root.findAll((n) => n.type === 'SectionMessageAction').length, 1);
});

test('a refused request has no retry button, since retrying cannot help', async () => {
  const { text, renderer } = await renderWith({ ok: false, status: 'error', code: 'api_auth', retryable: false, error: 'The ActPath service refused this app\'s request (HTTP 401).' });
  assert.match(text(), /refused the request/);
  assert.equal(renderer.root.findAll((n) => n.type === 'SectionMessageAction').length, 0);
});

test('transparency and minimal results render with their own badge text', async () => {
  for (const [name, label] of [['classified-chatbot', 'Transparency duties'], ['classified-minimal', 'Minimal risk']]) {
    const { renderer } = await renderWith({ ok: true, result: fixture(name) });
    const badge = renderer.root.findAll((n) => n.type === 'Lozenge' && n.props.testId === 'actpath-risk-badge')[0];
    assert.equal(textOf(badge.children), label);
  }
});

test('saving to the page sends the same answers and says how to find the page again', async () => {
  const result = fixture('classified-high-risk');
  let sent;
  globalThis.__savePage = async (payload) => {
    sent = payload;
    return { ok: true, saved: { label: 'aiact-high-risk', cql: 'actpathRisk = "HIGH-RISK"', property: { riskLabel: 'HIGH-RISK', classifiedOn: '2026-12-14' } }, result };
  };
  const question = fixture('needs-input-role');
  const { renderer, text } = await renderWith((payload) => ({ ok: true, result: payload.role ? result : question }));
  const deployer = renderer.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'We use an AI built by someone else')[0];
  await act(async () => { await deployer.props.onClick(); });
  const save = renderer.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'Save to page')[0];
  assert.ok(save, 'save button shown with a result');
  await act(async () => { await save.props.onClick(); });
  assert.deepEqual(sent, { role: 'deployer' });
  assert.match(text(), /Saved on this page/);
  assert.match(text(), /aiact-high-risk/);
  assert.match(text(), /actpathRisk = "HIGH-RISK"/);
  assert.match(text(), /Saved on this page: HIGH-RISK|Saved on this page: High-risk/);
});

test('a result saved earlier is shown in the header when the panel opens', async () => {
  globalThis.__pageState = { ok: true, saved: { riskLabel: 'TRANSPARENCY', classifiedOn: '2026-12-01' } };
  const { text } = await renderWith({ ok: true, result: fixture('classified-chatbot') });
  globalThis.__pageState = undefined;
  assert.match(text(), /Saved on this page: Transparency duties on 1 Dec 2026/);
});

test('a failed save shows an error box with its own retry, and the retry saves', async () => {
  const result = fixture('classified-minimal');
  let attempts = 0;
  globalThis.__savePage = async () => {
    attempts += 1;
    return attempts === 1
      ? { ok: false, code: 'forbidden', retryable: true, error: 'You do not have permission to update page properties.' }
      : { ok: true, saved: { label: 'aiact-minimal', cql: 'actpathRisk = "MINIMAL"', property: { riskLabel: 'MINIMAL' } }, result };
  };
  const { renderer, text } = await renderWith({ ok: true, result });
  const save = renderer.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'Save to page')[0];
  await act(async () => { await save.props.onClick(); });
  assert.match(text(), /Not saved on this page/);
  assert.match(text(), /permission/);
  const retry = renderer.root.findAll((n) => n.type === 'SectionMessageAction' && textOf(n.children) === 'Try saving again')[0];
  await act(async () => { await retry.props.onClick(); });
  assert.match(text(), /Saved on this page/);
});
