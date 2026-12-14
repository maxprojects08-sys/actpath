// Read Jira work items and write ActPath results back to them.
import api, { route } from '@forge/api';
import { adfToText, describe } from './text.js';
import { ActPathError, commentAdf, issueProperty, labelFor } from './actpath.js';

export const PROPERTY_KEY = 'actpath-classification';
const ISSUE_KEY = /^[A-Z][A-Z0-9_]+-\d+$/;

function checkKey(issueKey) {
  const key = String(issueKey ?? '').trim().toUpperCase();
  if (!ISSUE_KEY.test(key)) throw new ActPathError(`"${issueKey ?? ''}" is not a Jira work item key such as AI-12.`, 400);
  return key;
}

async function json(response, what) {
  if (response.status === 404) throw new ActPathError(`${what} was not found, or you do not have permission to see it.`, 404);
  if (response.status === 403 || response.status === 401) throw new ActPathError(`You do not have permission to ${what.toLowerCase()}.`, 403);
  if (!response.ok) throw new ActPathError(`Jira returned HTTP ${response.status} for ${what.toLowerCase()}.`, response.status);
  return response.status === 204 ? null : response.json();
}

/** Summary, description and labels of a work item, as the current user sees it. */
export async function readIssue(issueKey) {
  const key = checkKey(issueKey);
  const response = await api.asUser().requestJira(
    route`/rest/api/3/issue/${key}?fields=summary,description,labels,issuetype,project`,
    { headers: { Accept: 'application/json' } },
  );
  const issue = await json(response, `Work item ${key}`);
  const summary = issue.fields?.summary ?? '';
  const body = adfToText(issue.fields?.description);
  return {
    key,
    summary,
    body,
    labels: issue.fields?.labels ?? [],
    projectKey: issue.fields?.project?.key ?? null,
    text: describe(summary, body),
  };
}

export async function readSavedResult(issueKey) {
  const key = checkKey(issueKey);
  const response = await api.asUser().requestJira(route`/rest/api/3/issue/${key}/properties/${PROPERTY_KEY}`, {
    headers: { Accept: 'application/json' },
  });
  if (response.status === 404) return null;
  const data = await json(response, `The saved result of ${key}`);
  return data?.value ?? null;
}

/** Store the result on the work item: searchable property, verdict label (old ActPath labels replaced) and a comment. */
export async function saveResult(issue, result, request) {
  if (result.status !== 'classified') throw new ActPathError('Answer the open question before saving a result.', 400);
  const key = issue.key;
  const value = issueProperty(result, request);
  await json(await api.asUser().requestJira(route`/rest/api/3/issue/${key}/properties/${PROPERTY_KEY}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(value),
  }), `Save the result on ${key}`);

  const label = labelFor(result.verdict?.label);
  const labelOps = (issue.labels ?? []).filter((l) => l.startsWith('aiact-') && l !== label).map((l) => ({ remove: l }));
  if (label && !(issue.labels ?? []).includes(label)) labelOps.push({ add: label });
  if (labelOps.length) {
    await json(await api.asUser().requestJira(route`/rest/api/3/issue/${key}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ update: { labels: labelOps } }),
    }), `Update the labels of ${key}`);
  }

  const comment = await json(await api.asUser().requestJira(route`/rest/api/3/issue/${key}/comment`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ body: commentAdf(result) }),
  }), `Comment on ${key}`);

  return { issueKey: key, label, property: value, commentId: comment?.id ?? null };
}

const RISK_LABELS = new Set(['PROHIBITED', 'HIGH-RISK', 'TRANSPARENCY', 'GPAI', 'NOT HIGH-RISK', 'MINIMAL']);

/** Work items that carry a saved ActPath result, found with the property's JQL alias. */
export async function listClassified({ projectKey, riskLabel } = {}) {
  const clauses = ['aiActRisk IS NOT EMPTY'];
  if (projectKey && String(projectKey).trim()) {
    const project = String(projectKey).trim().toUpperCase();
    if (!/^[A-Z][A-Z0-9_]+$/.test(project)) throw new ActPathError(`"${projectKey}" is not a Jira project key.`, 400);
    clauses.push(`project = "${project}"`);
  }
  if (riskLabel && String(riskLabel).trim()) {
    const label = String(riskLabel).trim().toUpperCase();
    if (!RISK_LABELS.has(label)) throw new ActPathError(`riskLabel must be one of ${[...RISK_LABELS].join(', ')}.`, 400);
    clauses.push(`aiActRisk = "${label}"`);
  }
  const jql = `${clauses.join(' AND ')} ORDER BY aiActNextDeadline ASC, updated DESC`;
  const response = await api.asUser().requestJira(route`/rest/api/3/search/jql`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ jql, maxResults: 50, fields: ['summary', 'status'], properties: [PROPERTY_KEY] }),
  });
  const data = await json(response, 'Search work items');
  const issues = (data.issues ?? []).map((issue) => {
    const saved = issue.properties?.[PROPERTY_KEY] ?? {};
    return {
      key: issue.key,
      summary: issue.fields?.summary,
      status: issue.fields?.status?.name,
      riskLabel: saved.riskLabel ?? null,
      role: saved.role ?? null,
      annexIiiPoints: saved.annexIiiPoints ?? null,
      nextDeadline: saved.nextDeadline ?? null,
      classifiedOn: saved.classifiedOn ?? null,
    };
  });
  const counts = {};
  for (const issue of issues) counts[issue.riskLabel ?? 'unknown'] = (counts[issue.riskLabel ?? 'unknown'] ?? 0) + 1;
  return { jql, total: issues.length, counts, issues };
}
