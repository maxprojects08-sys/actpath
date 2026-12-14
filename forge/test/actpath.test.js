import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ActPathError, buildRequest, commentAdf, forAgent, issueProperty, labelFor, parsePoints } from '../src/actpath.js';

const classified = {
  status: 'classified',
  system: { title: 'CV ranker', role: 'deployer', annex_iii_points: [{ point_code: '4(a)', title: 'Annex III point 4(a)' }], understood: [] },
  question: null,
  verdict: { label: 'HIGH-RISK', plain_label: 'Potential high-risk AI system', why: 'Matches Annex III.', legal_basis: ['Article 26'], verified: true },
  duties: [
    { id: 'ai_literacy', title: 'Help your staff understand the AI they use', summary: 's', article: 'Article 4(1)', eurlex_url: 'https://eur-lex.europa.eu/x#art_4', applies_from: '2025-02-02', in_force: true, verified: true },
    { id: 'deployer_human_oversight', title: 'Assign human oversight', summary: 's', article: 'Article 26(2)', eurlex_url: null, applies_from: '2027-12-02', in_force: false, verified: true },
  ],
  duty_count: 3,
  next_deadline: { date: '2027-12-02', days: 353, duty_count: 1 },
  candidate_uses: [],
  citations: [{ article: 'Article 4(1)', eurlex_url: 'https://eur-lex.europa.eu/x#art_4' }, { article: 'Article 26(2)', eurlex_url: null }],
  provenance: { graph_version: 'g1', as_of: '2026-12-14', verified_claims: 3, total_claims: 3 },
  disclaimer: 'Legal information, not legal advice.',
};

test('buildRequest keeps a clean description and role', () => {
  const request = buildRequest({ description: '  We rank job applicants  ', role: ' Deployer ' });
  assert.equal(request.description, '  We rank job applicants  ');
  assert.equal(request.role, 'deployer');
  assert.equal(request.answers, undefined);
});

test('buildRequest rejects an empty description and a bad role', () => {
  assert.throws(() => buildRequest({ description: '   ' }), ActPathError);
  assert.throws(() => buildRequest({ description: 'x', role: 'owner' }), /provider/);
});

test('buildRequest truncates long text to the API limits', () => {
  const request = buildRequest({ description: 'a'.repeat(12000), title: 't'.repeat(300) });
  assert.equal(request.description.length, 10000);
  assert.equal(request.title.length, 255);
});

test('buildRequest lifts role and Annex III points out of answersJson', () => {
  const request = buildRequest({
    description: 'x',
    answersJson: '{"role":"provider","annex_iii_points":["5(b)"],"human_final_decision":true}',
  });
  assert.equal(request.role, 'provider');
  assert.deepEqual(request.annex_iii_points, ['5(b)']);
  assert.deepEqual(request.answers, { human_final_decision: true });
});

test('explicit role and points win over answersJson', () => {
  const request = buildRequest({ description: 'x', role: 'deployer', annexIiiPoints: '4(a)', answersJson: '{"role":"provider","annex_iii_points":["5(b)"]}' });
  assert.equal(request.role, 'deployer');
  assert.deepEqual(request.annex_iii_points, ['4(a)']);
  assert.equal(request.answers, undefined);
});

test('buildRequest rejects malformed answersJson and dates', () => {
  assert.throws(() => buildRequest({ description: 'x', answersJson: '{nope' }), /answersJson/);
  assert.throws(() => buildRequest({ description: 'x', asOf: '02/08/2027' }), /asOf/);
  assert.equal(buildRequest({ description: 'x', asOf: ' 2027-08-02 ' }).as_of, '2027-08-02');
});

test('parsePoints reads codes, prefixes and "none"', () => {
  assert.equal(parsePoints(undefined), null);
  assert.equal(parsePoints('  '), null);
  assert.deepEqual(parsePoints('none'), []);
  assert.deepEqual(parsePoints('NONE'), []);
  assert.deepEqual(parsePoints('4(a), 5(b)'), ['4(a)', '5(b)']);
  assert.deepEqual(parsePoints('Annex III 4(a)'), ['4(a)']);
  assert.deepEqual(parsePoints('Annex III point 4(a); annex iii 5(b)'), ['4(a)', '5(b)']);
  assert.deepEqual(parsePoints(['1(a)', 2]), ['1(a)', '2']);
});

test('labelFor maps verdicts to Jira labels', () => {
  assert.equal(labelFor('HIGH-RISK'), 'aiact-high-risk');
  assert.equal(labelFor('PROHIBITED'), 'aiact-prohibited');
  assert.equal(labelFor('POSSIBLY PROHIBITED'), 'aiact-prohibited');
  assert.equal(labelFor('NOT HIGH-RISK'), 'aiact-not-high-risk');
  assert.equal(labelFor('TRANSPARENCY'), 'aiact-transparency');
  assert.equal(labelFor(null), null);
  assert.equal(labelFor('---'), null);
});

test('forAgent returns the question and how to answer when input is needed', () => {
  const out = forAgent({
    status: 'needs_input', system: { role: null }, question: { id: 'role', question: 'Who?', options: [] },
    candidate_uses: [{ point_code: '4(a)' }], disclaimer: 'd',
  }, { kind: 'text' });
  assert.equal(out.status, 'needs_input');
  assert.equal(out.question.id, 'role');
  assert.match(out.howToAnswer, /answersJson/);
  assert.equal(out.verdict, undefined);
});

test('forAgent returns verdict, duties with links and provenance when classified', () => {
  const out = forAgent(classified, { kind: 'jira', issueKey: 'AI-1' });
  assert.equal(out.verdict.label, 'HIGH-RISK');
  assert.equal(out.duties.length, 2);
  assert.deepEqual(out.duties[0], {
    id: 'ai_literacy', title: 'Help your staff understand the AI they use', summary: 's', article: 'Article 4(1)',
    url: 'https://eur-lex.europa.eu/x#art_4', appliesFrom: '2025-02-02', inForce: true,
  });
  assert.equal(out.dutyCount, 3);
  assert.equal(out.candidateUses, undefined);
  assert.equal(out.source.issueKey, 'AI-1');
});

test('issueProperty stores searchable fields', () => {
  const value = issueProperty(classified, { role: 'deployer' });
  assert.equal(value.riskLabel, 'HIGH-RISK');
  assert.equal(value.annexIiiPoints, '4(a)');
  assert.equal(value.nextDeadline, '2027-12-02');
  assert.deepEqual(value.articles, ['Article 4(1)', 'Article 26(2)']);
  assert.equal(value.classifiedOn, '2026-12-14');
});

test('commentAdf builds a valid ADF document with linked articles', () => {
  const doc = commentAdf(classified);
  assert.equal(doc.type, 'doc');
  assert.equal(doc.version, 1);
  const json = JSON.stringify(doc);
  assert.match(json, /HIGH-RISK/);
  assert.match(json, /"href":"https:\/\/eur-lex.europa.eu\/x#art_4"/);
  assert.match(json, /applies from 2027-12-02/);
  assert.match(json, /in force since 2025-02-02/);
  assert.match(json, /and 1 more duties/);
  const list = doc.content.find((node) => node.type === 'bulletList');
  assert.equal(list.content.length, 2);
  // ADF rejects empty text nodes.
  const walk = (node) => {
    if (node.type === 'text') assert.ok(node.text.length > 0 || node.text === '', 'text node');
    (node.content ?? []).forEach(walk);
  };
  walk(doc);
});

test('commentAdf never emits empty text nodes, which Jira rejects', () => {
  const empties = [];
  const walk = (node) => {
    if (node.type === 'text' && node.text === '') empties.push(node);
    (node.content ?? []).forEach(walk);
  };
  walk(commentAdf({ ...classified, duties: [{ ...classified.duties[0], applies_from: null }] }));
  assert.deepEqual(empties, []);
});
