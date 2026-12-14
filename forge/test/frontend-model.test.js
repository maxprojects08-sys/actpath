import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  answeredSummary, bridgeErrorResponse, citationGroups, citationList, deadlineSentence, errorKind, eurlexUrlFor, formatDate, groupDuties, mergeAnswers,
  provenanceSentence, relativeDays, requestPayload, riskStyle, RISK_STYLES, viewState,
} from '../src/frontend/components/model.js';

const fixture = (name) => JSON.parse(readFileSync(new URL(`./fixtures/${name}.json`, import.meta.url)));
const highRisk = fixture('classified-high-risk');
const question = fixture('needs-input-role');
const chatbot = fixture('classified-chatbot');
const minimal = fixture('classified-minimal');

test('every verdict label the API can return has a style with a text label and a meaning', () => {
  for (const label of ['PROHIBITED', 'HIGH-RISK', 'TRANSPARENCY', 'GPAI', 'NOT HIGH-RISK', 'MINIMAL']) {
    const style = riskStyle(label);
    assert.ok(RISK_STYLES[label], label);
    assert.ok(style.short.length > 2 && style.meaning.endsWith('.'), label);
  }
  assert.equal(riskStyle('high-risk').short, 'High-risk');
  assert.equal(riskStyle(undefined).short, 'Not classified');
  assert.equal(riskStyle('SOMETHING NEW').short, 'SOMETHING NEW');
});

test('dates read the same everywhere', () => {
  assert.equal(formatDate('2027-12-02'), '2 Dec 2027');
  assert.equal(formatDate('2025-02-02T00:00:00Z'), '2 Feb 2025');
  assert.equal(formatDate('soon'), null);
  assert.equal(relativeDays(353), 'in 353 days');
  assert.equal(relativeDays(1), 'in 1 day');
  assert.equal(relativeDays(0), 'today');
  assert.equal(relativeDays(-3), '3 days ago');
  assert.equal(deadlineSentence(highRisk.next_deadline), '7 duties start on 2 Dec 2027, in 353 days.');
  assert.equal(deadlineSentence(null), null);
});

test('duties are grouped: in force first, then each upcoming date in order, then undated', () => {
  const groups = groupDuties([
    { id: 'c', applies_from: '2028-08-02', in_force: false },
    { id: 'a', applies_from: '2025-02-02', in_force: true },
    { id: 'u', applies_from: null, in_force: false },
    { id: 'b', applies_from: '2027-12-02', in_force: false },
    { id: 'b2', applies_from: '2027-12-02', in_force: false },
  ]);
  assert.deepEqual(groups.map((g) => g.id), ['in-force', 'from-2027-12-02', 'from-2028-08-02', 'undated']);
  assert.equal(groups[1].heading, 'From 2 Dec 2027');
  assert.equal(groups[1].summary, 'From 2 Dec 2027: 2 duties');
  const real = groupDuties(highRisk.duties);
  assert.equal(real[0].heading, 'In force now');
  assert.equal(real.reduce((n, g) => n + g.duties.length, 0), highRisk.duties.length);
});

test('citations link only to Regulation (EU) 2024/1689 and are deduplicated', () => {
  assert.match(eurlexUrlFor('Article 26(1)'), /CELEX%3A02024R1689.*#art_26$/);
  assert.match(eurlexUrlFor('Articles 6(2), 113; Annex III'), /#art_6$/);
  assert.match(eurlexUrlFor('Annex III, point 4(a)'), /#anx_III$/);
  assert.equal(eurlexUrlFor('Article 1(5) and Article 4, Regulation (EU) 2026/1744'), null);
  assert.equal(eurlexUrlFor('Original Article 113(3)(c): Article 6(1) applied from 2 August 2027'), null);
  assert.equal(eurlexUrlFor(''), null);
  const list = citationList(highRisk);
  const labels = list.map((c) => c.label);
  assert.equal(new Set(labels).size, labels.length);
  const art26 = list.find((c) => c.label === 'Article 26(1)');
  assert.equal(art26.url, highRisk.duties.find((d) => d.article === 'Article 26(1)').eurlex_url);
  for (const c of list) if (c.url) assert.match(c.url, /^https:\/\/eur-lex\.europa\.eu\//);
});

test('answers accumulate, later answers win, and map onto the resolver payload', () => {
  const roleOption = question.question.options.find((o) => o.value === 'gpai_provider');
  let answers = mergeAnswers({}, roleOption);
  assert.deepEqual(answers, { role: 'provider', provides_gpai_model: true });
  answers = mergeAnswers(answers, { facts: { role: 'deployer' } });
  assert.equal(answers.role, 'deployer');
  assert.deepEqual(requestPayload(answers), { role: 'deployer', answers: { provides_gpai_model: true } });
  assert.deepEqual(requestPayload({ annex_iii_points: [] }), { annexIiiPoints: 'none' });
  assert.deepEqual(requestPayload({ annex_iii_points: ['4(a)', '4(b)'] }), { annexIiiPoints: '4(a),4(b)' });
  assert.deepEqual(requestPayload({}), {});
  assert.deepEqual(answeredSummary({ role: 'deployer', human_final_decision: true }),
    ['Deployer (you use it)', 'A person makes the final decision']);
});

test('resolver responses map to exactly one UI state', () => {
  assert.equal(viewState(null).kind, 'idle');
  assert.equal(viewState({ ok: true, result: highRisk }).kind, 'result');
  assert.equal(viewState({ ok: true, result: chatbot }).kind, 'result');
  assert.equal(viewState({ ok: true, result: minimal }).kind, 'result');
  assert.equal(viewState({ ok: true, result: question }).kind, 'question');
  assert.equal(viewState({ ok: true, result: { ...highRisk, verdict: null } }).kind, 'no-verdict');
  assert.equal(viewState({ ok: false, error: 'This page has no text to read.' }).kind, 'empty');
  const timeout = viewState({ ok: false, status: 'error', error: 'The ActPath API did not answer in time. Try again in a moment.' });
  assert.deepEqual([timeout.kind, timeout.retryable], ['error', true]);
  assert.equal(viewState({ ok: true, result: { status: 'weird' } }).kind, 'error');
  const missing = viewState({ ok: false, code: 'api_not_found', retryable: true, error: 'HTTP 404' });
  assert.deepEqual([missing.kind, missing.code, missing.title, missing.retryable], ['error', 'api_not_found', 'The ActPath service is unavailable', true]);
  assert.equal(viewState({ ok: false, code: 'nonsense', error: 'x' }).title, 'ActPath could not check this');
  assert.equal(bridgeErrorResponse(new Error('Function timed out')).code, 'forge_timeout');
  assert.equal(bridgeErrorResponse(new Error('Request failed with status code 401')).code, 'forge_auth');
  assert.equal(bridgeErrorResponse(new Error('weird')).code, 'forge_error');
  assert.equal(errorKind('This work item has no summary or description to read.'), 'empty');
});

test('provenance sentence states how many claims were re-checked', () => {
  const sentence = provenanceSentence(highRisk.provenance);
  assert.match(sentence, /^\d+ of \d+ claims re-checked against the legal graph/);
  assert.equal(provenanceSentence(null), null);
});

test('legal sources are compacted to one link per article, other acts kept as text', () => {
  const { linked, other } = citationGroups(fixture('classified-high-risk'));
  const art26 = linked.find((g) => g.label === 'Article 26');
  assert.equal(art26.text, 'Article 26(1), (2), (4), (5), (6), (7), (11)');
  assert.match(art26.url, /#art_26$/);
  assert.equal(linked.find((g) => g.label === 'Article 3').text, 'Article 3(4)');
  // The verdict's own basis, named in the plain label, comes first even when legal_basis was trimmed.
  assert.deepEqual(linked.slice(0, 2).map((g) => g.text), ['Article 6(2)', 'Annex III']);
  assert.deepEqual(other, ['Article 1(5) and Article 4, Regulation (EU) 2026/1744']);
  const annex = citationGroups({ verdict: { legal_basis: ['Annex III, point 4(a)', 'Annex III'] } }).linked;
  assert.deepEqual(annex.map((g) => g.text), ['Annex III, point 4(a)']);
});
