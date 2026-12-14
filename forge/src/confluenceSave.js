// Save an ActPath result on a Confluence page and show it in the page byline.
// The result is stored as a content property (indexed for CQL: actpathRisk = "HIGH-RISK") plus an aiact-* page label,
// so teams can find every high-risk design page the same way they find high-risk Jira work items.
import api, { route } from '@forge/api';
import { ActPathError, issueProperty, labelFor } from './actpath.js';

/** Content property keys may only use letters, digits and underscores (Forge confluence:contentProperty). */
export const PAGE_PROPERTY_KEY = 'actpath_classification';
const DEFAULT_TITLE = 'EU AI Act check';
const SHORT = {
  PROHIBITED: 'Prohibited', 'POSSIBLY PROHIBITED': 'Possibly prohibited', 'HIGH-RISK': 'High-risk', TRANSPARENCY: 'Transparency duties',
  GPAI: 'General-purpose AI', 'NOT HIGH-RISK': 'Not high-risk', MINIMAL: 'Minimal risk',
};

const asUser = (path, init) => api.asUser().requestConfluence(path, init);
const asApp = (path, init) => api.asApp().requestConfluence(path, init);

function checkId(pageId) {
  const id = String(pageId ?? '').trim();
  if (!/^\d+$/.test(id)) throw new ActPathError(`"${pageId ?? ''}" is not a Confluence page ID.`, 400);
  return id;
}

async function json(response, what) {
  if (response.status === 404) throw new ActPathError(`${what}: not found, or you do not have permission.`, 404);
  if (response.status === 401 || response.status === 403) throw new ActPathError(`You do not have permission to ${what.toLowerCase()}.`, 403);
  if (!response.ok) throw new ActPathError(`Confluence returned HTTP ${response.status} (${what.toLowerCase()}).`, response.status);
  return response.status === 204 ? null : response.json();
}

/** What is stored on the page: the same fields as the Jira issue property, plus the page title it was read from. */
export function pageProperty(result, request, page) {
  return { ...issueProperty(result, request), pageTitle: page?.title ?? null };
}

/** Byline text for a saved value: "AI Act: High-risk", or the default title when nothing is saved. */
export function bylineFor(saved) {
  if (!saved?.riskLabel) {
    return { title: DEFAULT_TITLE, tooltip: "Check this page's AI system against the EU AI Act" };
  }
  const short = SHORT[saved.riskLabel] ?? saved.riskLabel;
  const next = saved.nextDeadline ? ` Next duties start on ${saved.nextDeadline}.` : '';
  const on = saved.classifiedOn ? ` Checked on ${saved.classifiedOn}.` : '';
  return { title: `AI Act: ${short}`, tooltip: `EU AI Act: ${saved.plainLabel ?? short}.${next}${on} Open to see duties and articles.` };
}

/** The saved property as {id, version, value}, or null. */
export async function readPageProperty(pageId, request = asUser) {
  const id = checkId(pageId);
  const response = await request(route`/wiki/api/v2/pages/${id}/properties?key=${PAGE_PROPERTY_KEY}`, { headers: { Accept: 'application/json' } });
  if (response.status === 404) return null;
  const data = await json(response, `Read the saved result of page ${id}`);
  const item = data?.results?.[0];
  return item ? { id: item.id, version: item.version?.number ?? 1, value: item.value ?? null } : null;
}

export async function readSavedPageResult(pageId, request = asUser) {
  return (await readPageProperty(pageId, request))?.value ?? null;
}

async function pageLabels(id, request) {
  const response = await request(route`/wiki/api/v2/pages/${id}/labels?limit=100`, { headers: { Accept: 'application/json' } });
  const data = await json(response, `Read the labels of page ${id}`);
  return (data?.results ?? []).map((l) => l.name);
}

/** Store the result on the page: property (create or bump its version) and one aiact-* label, replacing older ones. */
export async function savePageResult(page, result, request, call = asUser) {
  if (result.status !== 'classified' || !result.verdict) throw new ActPathError('Answer the open question before saving a result.', 400);
  const id = checkId(page.id);
  const value = pageProperty(result, request, page);
  const existing = await readPageProperty(id, call);
  const body = { key: PAGE_PROPERTY_KEY, value };
  if (existing) {
    await json(await call(route`/wiki/api/v2/pages/${id}/properties/${existing.id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ ...body, version: { number: existing.version + 1, message: 'ActPath EU AI Act check' } }),
    }), `Save the result on page ${id}`);
  } else {
    await json(await call(route`/wiki/api/v2/pages/${id}/properties`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
    }), `Save the result on page ${id}`);
  }

  const label = labelFor(result.verdict.label);
  const labels = await pageLabels(id, call);
  for (const old of labels.filter((l) => l.startsWith('aiact-') && l !== label)) {
    await json(await call(route`/wiki/rest/api/content/${id}/label?name=${old}`, { method: 'DELETE' }), `Remove label ${old} from page ${id}`);
  }
  if (label && !labels.includes(label)) {
    await json(await call(route`/wiki/rest/api/content/${id}/label`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify([{ prefix: 'global', name: label }]),
    }), `Label page ${id}`);
  }
  return { pageId: id, label, property: value, byline: bylineFor(value), cql: `actpathRisk = "${value.riskLabel}"` };
}

/**
 * dynamicProperties handler of the byline item: shows the saved verdict ("AI Act: High-risk") on every page view.
 * Runs on page load and again when the panel closes, so a save shows at once. Never throws: on any failure the
 * byline keeps its default title.
 */
export async function bylineProperties(payload, request = asApp) {
  try {
    const id = payload?.extension?.content?.id;
    if (!id) return bylineFor(null);
    return bylineFor(await readSavedPageResult(id, request));
  } catch {
    return bylineFor(null);
  }
}

const RISK_LABELS = ['PROHIBITED', 'HIGH-RISK', 'TRANSPARENCY', 'GPAI', 'NOT HIGH-RISK', 'MINIMAL'];

/** CQL for pages that carry an ActPath label, optionally one risk level only. */
export function classifiedPagesCql(riskLabel) {
  const wanted = riskLabel ? [String(riskLabel).trim().toUpperCase()] : RISK_LABELS;
  if (wanted.some((l) => !RISK_LABELS.includes(l))) throw new ActPathError(`riskLabel must be one of ${RISK_LABELS.join(', ')}.`, 400);
  const labels = wanted.map((l) => `"${labelFor(l)}"`).join(', ');
  return `type = page AND label IN (${labels}) ORDER BY lastmodified DESC`;
}

/**
 * Confluence pages with a saved ActPath result, for the AI Act register: found by label with CQL, then each
 * page's saved property is read (at most 25 pages), as the current user sees them.
 */
export async function listClassifiedPages({ riskLabel } = {}, call = asUser) {
  const cql = classifiedPagesCql(riskLabel);
  const response = await call(route`/wiki/rest/api/search?cql=${cql}&limit=25`, { headers: { Accept: 'application/json' } });
  const data = await json(response, 'Search Confluence pages');
  const hits = (data?.results ?? []).filter((r) => r.content?.id);
  const pages = await Promise.all(hits.map(async (hit) => {
    const saved = await readSavedPageResult(hit.content.id, call).catch(() => null);
    return {
      id: String(hit.content.id),
      title: hit.content.title ?? hit.title ?? '',
      url: hit.content._links?.webui ? `/wiki${hit.content._links.webui}` : (hit.url ? `/wiki${hit.url}` : null),
      riskLabel: saved?.riskLabel ?? null,
      role: saved?.role ?? null,
      nextDeadline: saved?.nextDeadline ?? null,
      classifiedOn: saved?.classifiedOn ?? null,
    };
  }));
  const counts = {};
  for (const page of pages) counts[page.riskLabel ?? 'unknown'] = (counts[page.riskLabel ?? 'unknown'] ?? 0) + 1;
  return { cql, total: pages.length, counts, pages };
}
