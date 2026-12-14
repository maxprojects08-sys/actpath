import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import React from 'react';
import TestRenderer, { act } from 'react-test-renderer';
import { importBundled } from './support/bundle.js';

globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const fixture = (name) => JSON.parse(readFileSync(new URL(`./fixtures/${name}.json`, import.meta.url)));
const { IssuePanel } = await importBundled('src/frontend/issue-panel.jsx');
const textOf = (n) => (n == null ? '' : typeof n === 'string' ? n : Array.isArray(n) ? n.map(textOf).join(' ') : textOf(n.children));

test('the Jira panel answers the question, saves with the same answers and confirms label, comment and JQL', async () => {
  const result = fixture('classified-high-risk');
  const calls = [];
  globalThis.__invoke = async (key, payload) => {
    calls.push({ key, payload });
    if (key === 'warmUp') return { ok: true };
    if (key === 'issueState') return { ok: true, issueKey: 'AI-1', saved: { riskLabel: 'MINIMAL', role: 'deployer', classifiedOn: '2026-12-01' } };
    if (key === 'graphContext') return { status: 'ok', summary: 'x', used: [{ id: 'comments', label: 'Comments', count: 1, refs: ['10001'] }, { id: 'linkedConfluencePages', label: 'Linked Confluence pages', count: 1, refs: ['Candidate ranking model spec'] }], sources: [] };
    if (key === 'publishFinding') return { status: 'ok', summary: 'x', publication: { published: false, reason: 'not_connected', connections: 0 } };
    if (key === 'saveIssue') return { ok: true, saved: { issueKey: 'AI-1', label: 'aiact-high-risk', commentId: '10', property: { riskLabel: 'HIGH-RISK' } }, result };
    return { ok: true, issueKey: 'AI-1', result: payload.role ? result : fixture('needs-input-role') };
  };
  let r;
  await act(async () => { r = TestRenderer.create(React.createElement(IssuePanel)); });
  const text = () => textOf(r.toJSON());
  assert.match(text(), /Saved on this work item: Minimal risk Deployer \(you use it\) · saved 1 Dec 2026/);
  const deployer = r.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'We use an AI built by someone else')[0];
  await act(async () => { await deployer.props.onClick(); });
  const save = r.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'Save to work item')[0];
  await act(async () => { await save.props.onClick(); });
  assert.deepEqual(calls.find((c) => c.key === 'saveIssue').payload, { role: 'deployer' });
  assert.match(text(), /Saved on this work item/);
  assert.match(text(), /aiact-high-risk, and a comment lists the duties and articles/);
  assert.match(text(), /aiActRisk = "HIGH-RISK"/);
  assert.match(text(), /Saved on this work item: High-risk/);
});

test('the Jira panel shows Teamwork Graph context and explains how to connect before publishing', async () => {
  const result = fixture('classified-high-risk');
  const calls = [];
  globalThis.__invoke = async (key, payload) => {
    calls.push({ key, payload });
    if (key === 'warmUp' || key === 'issueState') return { ok: true, saved: null };
    if (key === 'graphContext') return { status: 'ok', summary: 'Used 2 comments and 1 linked Confluence page from Teamwork Graph.', used: [], sources: [{ id: 'comments', label: 'Comments', status: 'ok' }, { id: 'goals', label: 'Goals', status: 'empty' }] };
    if (key === 'publishFinding') return { status: 'ok', publication: { published: false, reason: 'not_connected', connections: 0 } };
    return { ok: true, result };
  };
  let r;
  await act(async () => { r = TestRenderer.create(React.createElement(IssuePanel, { key: 'graph' })); });
  const text = () => textOf(r.toJSON());
  assert.match(text(), /Used 2 comments and 1 linked Confluence page from Teamwork Graph\./);
  const publish = r.root.findAll((n) => n.type === 'Button' && textOf(n.children) === 'Publish to Teamwork Graph')[0];
  await act(async () => { await publish.props.onClick(); });
  assert.deepEqual(calls.find((c) => c.key === 'publishFinding').payload, { answers: {} });
  assert.match(text(), /has not connected the ActPath findings connector/);
  assert.match(text(), /Goals: nothing found/);
});

test('when Teamwork Graph is unavailable the panel says so quietly and the check still shows', async () => {
  globalThis.__invoke = async (key) => {
    if (key === 'graphContext') return { status: 'error', error: 'scopes not granted' };
    if (key === 'warmUp' || key === 'issueState') return { ok: true };
    return { ok: true, result: fixture('classified-minimal') };
  };
  let r;
  await act(async () => { r = TestRenderer.create(React.createElement(IssuePanel)); });
  const text = textOf(r.toJSON());
  assert.match(text, /Minimal risk/);
  assert.match(text, /Context not read: scopes not granted/);
});
