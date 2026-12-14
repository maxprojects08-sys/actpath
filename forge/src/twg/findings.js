// Turn an ActPath classification into a Teamwork Graph `atlassian:document` and publish it through the app's
// `graph:connector`. The document is associated with the Jira work item it screens, so the finding shows up next to
// the work item in Atlassian search and Rovo, and other apps and agents can read it from the graph.
//
// Pure apart from the injected `graph` (the @forge/teamwork-graph client) and `store` (a small key-value store),
// so it is unit tested without Forge.

export const OBJECT_TYPE = 'atlassian:document';
export const SCHEMA_VERSION = '1.0';
const CONNECTIONS_KEY = 'twg-connections';
const MAX_TEXT_CHARS = 20000;
const MAX_DUTIES = 25;

export class FindingError extends Error {
  constructor(message, status = 400) {
    super(message);
    this.name = 'FindingError';
    this.status = status;
  }
}

const ISSUE_KEY = /^[A-Z][A-Z0-9_]+-\d+$/;

/** Stable external id: one finding per work item, so re-screening replaces the old finding instead of adding one. */
export function findingId(issueKey) {
  const key = String(issueKey ?? '').trim().toUpperCase();
  if (!ISSUE_KEY.test(key)) throw new FindingError(`"${issueKey ?? ''}" is not a Jira work item key such as AI-12.`);
  return `actpath-eu-ai-act-${key}`;
}

const labelSlug = (label) => String(label ?? 'unclassified').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

/** Plain-text body of the finding: verdict, why, duties with articles and dates, provenance and disclaimer. */
export function findingText(result, issue) {
  const v = result?.verdict;
  const lines = [];
  // The work item's summary stays out on purpose: the finding is visible site-wide, the work item may not be.
  lines.push(`EU AI Act screening of Jira work item ${issue.key}`);
  lines.push('');
  lines.push(`Verdict: ${v?.label ?? 'not classified'}${v?.plain_label ? ` (${v.plain_label})` : ''}`);
  if (v?.why) lines.push(`Why: ${v.why}`);
  const role = result?.system?.role;
  if (role) lines.push(`Role: ${role}`);
  const points = (result?.system?.annex_iii_points ?? []).map((p) => `Annex III ${p.point_code}${p.title ? ` (${p.title})` : ''}`);
  if (points.length) lines.push(`Use case: ${points.join('; ')}`);
  if (v?.legal_basis?.length) lines.push(`Legal basis: ${v.legal_basis.join('; ')}`);
  if (result?.next_deadline?.date) {
    lines.push(`Next deadline: ${result.next_deadline.date} (${result.next_deadline.duty_count ?? 0} duties start then)`);
  }
  const duties = (result?.duties ?? []).slice(0, MAX_DUTIES);
  if (duties.length) {
    lines.push('');
    lines.push(`Duties (${result.duty_count ?? duties.length}):`);
    for (const d of duties) {
      const when = d.applies_from ? `${d.in_force ? 'in force since' : 'applies from'} ${d.applies_from}` : 'date not set';
      lines.push(`- ${d.title} — ${d.article}, ${when}${d.eurlex_url ? ` — ${d.eurlex_url}` : ''}`);
    }
  }
  const p = result?.provenance;
  if (p) {
    lines.push('');
    lines.push(`Checked against the ActPath legal graph ${p.graph_version ?? ''} on ${p.as_of ?? ''}: ${p.verified_claims ?? 0}/${p.total_claims ?? 0} claims re-verified.`.replace(/\s+/g, ' '));
  }
  if (result?.disclaimer) lines.push(result.disclaimer);
  const text = lines.join('\n');
  return text.length > MAX_TEXT_CHARS ? `${text.slice(0, MAX_TEXT_CHARS - 1)}…` : text;
}

/**
 * Build the `atlassian:document` object for one classified work item.
 * `issue` needs { key, url, restricted? }. `now` is injectable for tests.
 * Visibility is the whole Atlassian workspace (site users). So the document never repeats the work item's summary,
 * and work items under an issue security level are refused (`issue.restricted`); an admin who needs narrower
 * visibility leaves the connector off.
 */
export function findingDocument(result, issue, { now = new Date() } = {}) {
  if (result?.status !== 'classified' || !result?.verdict) {
    throw new FindingError('Only a completed classification can be published to Teamwork Graph. Answer the open question first.');
  }
  if (!issue?.url || !/^https:\/\//.test(issue.url)) throw new FindingError('The work item URL is needed to publish the finding.');
  if (issue.restricted) {
    throw new FindingError(`${issue.key} has an issue security level, so its finding is not published to the site-wide graph.`, 403);
  }
  const id = findingId(issue.key);
  const at = now.toISOString();
  const label = result.verdict.label;
  return {
    schemaVersion: SCHEMA_VERSION,
    id,
    updateSequenceNumber: now.getTime(),
    displayName: `EU AI Act: ${issue.key} is ${label}`.slice(0, 255),
    description: (result.verdict.plain_label ?? label).slice(0, 255),
    url: issue.url,
    createdAt: at,
    lastUpdatedAt: at,
    permissions: [{ accessControls: [{ principals: [{ type: 'ATLASSIAN_WORKSPACE' }] }] }],
    associations: {
      lastUpdatedAt: at,
      updateSequenceNumber: now.getTime(),
      set: [{ associationType: 'issueIdOrKeys', values: [issue.key] }],
    },
    [OBJECT_TYPE]: {
      type: { category: 'DOCUMENT', mimeType: 'text/plain' },
      content: { mimeType: 'text/plain', text: findingText(result, issue) },
      labels: ['actpath', 'eu-ai-act', `ai-act-${labelSlug(label)}`],
    },
  };
}

// ---- Connections --------------------------------------------------------------------------------------------
// An org admin connects the connector in Atlassian Administration. Forge then calls onConnectionChange with the
// connectionId that every setObjects call needs. ActPath keeps the ids in app storage.

export async function connectionIds(store) {
  const ids = await store.get(CONNECTIONS_KEY);
  return Array.isArray(ids) ? ids : [];
}

/** Handler body for the connector's onConnectionChange: remember CREATED/UPDATED connections, forget DELETED ones. */
export async function recordConnectionChange(store, event) {
  const action = String(event?.action ?? '').toUpperCase();
  const id = event?.connectionId ? String(event.connectionId) : '';
  if (!id) throw new FindingError('onConnectionChange arrived without a connectionId.');
  const ids = await connectionIds(store);
  let next = ids;
  if (action === 'CREATED' || action === 'UPDATED') next = ids.includes(id) ? ids : [...ids, id];
  else if (action === 'DELETED') next = ids.filter((x) => x !== id);
  else throw new FindingError(`Unknown connection action "${event?.action}".`);
  if (next !== ids) await store.set(CONNECTIONS_KEY, next);
  return { action, connectionId: id, connections: next.length };
}

/**
 * Publish (or replace) the finding for one work item on every active connection.
 * Returns { published: boolean, reason?, connections, accepted, rejected } and never throws for "not connected",
 * because publishing is a bonus on top of saving the result to the work item.
 */
export async function publishFinding({ graph, store, result, issue, now }) {
  const object = findingDocument(result, issue, { now });
  const ids = await connectionIds(store);
  if (!ids.length) {
    return { published: false, reason: 'not_connected', connections: 0, accepted: 0, rejected: [] };
  }
  let accepted = 0;
  const rejected = [];
  const errors = [];
  for (const connectionId of ids) {
    const response = await graph.setObjects({ objects: [object], connectionId });
    if (!response?.success) {
      errors.push(response?.error ?? 'setObjects failed');
      continue;
    }
    accepted += response.results?.accepted?.length ?? 0;
    for (const r of response.results?.rejected ?? []) rejected.push(...(r.errors ?? []).map((e) => e.message));
  }
  const published = accepted > 0;
  return {
    published,
    reason: published ? undefined : (errors[0] ?? rejected[0] ?? 'rejected'),
    connections: ids.length,
    accepted,
    rejected,
    objectId: object.id,
  };
}

/** Remove the finding for one work item, e.g. when the saved result is cleared. */
export async function withdrawFinding({ graph, store, issueKey }) {
  const id = findingId(issueKey);
  const ids = await connectionIds(store);
  const errors = [];
  for (const connectionId of ids) {
    const response = await graph.deleteObjectsByExternalId({ objectType: OBJECT_TYPE, externalIds: [id], connectionId });
    if (!response?.success) errors.push(response?.error ?? 'deleteObjectsByExternalId failed');
  }
  return { withdrawn: ids.length > 0 && errors.length < ids.length, connections: ids.length, errors };
}
