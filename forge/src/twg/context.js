// Gather the Teamwork Graph context around a Jira work item and turn it into extra description text for ActPath.
//
// A work item's summary and description rarely hold every fact the EU AI Act screening needs. The facts that decide
// a classification (who the system affects, whether a person takes the final decision, whether the team builds the
// system or buys it) are often in the parent epic, a comment, a goal or a linked Confluence spec. Teamwork Graph
// returns all of these through one API, as the current user sees them.
//
// This module is pure: the caller passes a `request(query, variables)` function, so it runs in unit tests without
// Forge. In the app, `request` wraps `api.asUser().requestTeamworkGraph` (see ./index.js).

import {
  CUSTOM_QUERY,
  PAGE_SIZE,
  PERSISTED_QUERIES,
  WORK_ITEM_COMMENTS,
  WORK_ITEM_DEV_ARTIFACTS,
  WORK_ITEM_GOALS,
  WORK_ITEM_HIERARCHY,
} from './queries.js';

/** Characters of graph context added to the description. ActPath accepts 10,000 characters in total. */
export const MAX_CONTEXT_CHARS = 6000;
/** ActPath's own limit on the description it screens (see buildRequest in ../actpath.js). */
export const ACTPATH_MAX_CHARS = 10000;
/** Items per source, so one busy source (25 linked work items) cannot crowd out comments or pages. */
export const MAX_ITEMS_PER_SOURCE = 6;
/** Per-query time limit: graph context is a bonus and must never push the action past Forge's time limit. */
export const QUERY_TIMEOUT_MS = 5000;
const MAX_ITEM_CHARS = 600;
const COMMENT_WINDOW = 'P90D';

export class TeamworkGraphError extends Error {
  constructor(message, { status, code } = {}) {
    super(message);
    this.name = 'TeamworkGraphError';
    this.status = status;
    this.code = code;
  }
}

const CLOUD_ID = /^[0-9a-f-]{36}$/i;
const NUMERIC_ID = /^\d+$/;

/** ARI of a Jira work item: ari:cloud:jira:<cloudId>:issue/<numeric issue id>. Curated queries take ARIs, not keys. */
export function workItemAri(cloudId, issueId) {
  const cloud = String(cloudId ?? '').trim();
  const id = String(issueId ?? '').trim();
  if (!CLOUD_ID.test(cloud)) throw new TeamworkGraphError('A Jira cloud ID is needed to address the work item in Teamwork Graph.');
  if (!NUMERIC_ID.test(id)) throw new TeamworkGraphError('A numeric Jira issue ID is needed to address the work item in Teamwork Graph.');
  return `ari:cloud:jira:${cloud}:issue/${id}`;
}

/** Run one GraphQL document and return `data`, or throw with the first GraphQL error. */
export async function runQuery(request, query, variables, { timeoutMs = QUERY_TIMEOUT_MS } = {}) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new TeamworkGraphError(`Teamwork Graph did not answer within ${timeoutMs} ms.`, { code: 'TIMEOUT' })), timeoutMs);
  });
  let response;
  try {
    response = await Promise.race([request(query, variables), timeout]);
  } finally {
    clearTimeout(timer);
  }
  if (response && typeof response.ok === 'boolean' && !response.ok) {
    throw new TeamworkGraphError(`Teamwork Graph returned HTTP ${response.status}.`, { status: response.status });
  }
  const body = typeof response?.json === 'function' ? await response.json() : response;
  const errors = Array.isArray(body?.errors) ? body.errors : [];
  const data = body?.data;
  const nothing = !data || Object.values(data).every((value) => value === null || value === undefined);
  if (errors.length && nothing) {
    const first = errors[0] ?? {};
    const code = first.extensions?.errorType ?? first.extensions?.code ?? first.extensions?.classification;
    throw new TeamworkGraphError(first.message ?? 'Teamwork Graph returned an error.', { code });
  }
  return data ?? {};
}

/** Nodes of a curated-query connection, keeping only the typenames asked for. */
export function connectionNodes(connection, typenames) {
  const wanted = typenames ? new Set(typenames) : null;
  return (connection?.edges ?? [])
    .map((edge) => edge?.node)
    .filter((node) => node && (!wanted || wanted.has(node.__typename)));
}

/** Objects in a `customQuery` result. Each column value is a single node or a list node; both carry `data`. */
export function customQueryObjects(connection) {
  const objects = [];
  for (const edge of connection?.edges ?? []) {
    for (const column of edge?.node?.columns ?? []) {
      const value = column?.value;
      if (!value) continue;
      if (value.__typename === 'CypherQueryResultListNode') {
        for (const item of value.nodes ?? []) if (item?.data) objects.push(item.data);
      } else if (value.data) {
        objects.push(value.data);
      }
    }
  }
  return objects;
}

/** Text of a plain string or an Atlassian Document Format tree (comment bodies may arrive as either). */
export function plainText(value) {
  if (value === null || value === undefined) return '';
  if (typeof value === 'string') {
    const trimmed = value.trim();
    if (trimmed.startsWith('{') && trimmed.includes('"type"')) {
      try { return plainText(JSON.parse(trimmed)); } catch { return value; }
    }
    return value;
  }
  if (Array.isArray(value)) return value.map(plainText).join(' ');
  if (typeof value === 'object') {
    if (typeof value.text === 'string') return value.text;
    if (value.content !== undefined) return plainText(value.content);
    return '';
  }
  return String(value);
}

const clean = (value, max = MAX_ITEM_CHARS) => {
  const text = plainText(value).replace(/\s+/g, ' ').trim();
  return text.length > max ? `${text.slice(0, max - 1).trimEnd()}…` : text;
};

/**
 * The sources ActPath reads. Each runs on its own, so a missing scope, a Preview schema change or an empty
 * result in one source never stops the others or the classification itself.
 */
export function contextSources(queryKeys = {}) {
  const sources = [
    {
      id: 'relatedWorkItems',
      label: 'Related work items',
      query: WORK_ITEM_HIERARCHY,
      field: 'jiraWorkItemHierarchy',
      variables: (ari) => ({ id: ari, first: PAGE_SIZE }),
      read: (data) => connectionNodes(data.jiraWorkItemHierarchy, ['JiraWorkItem']).map((n) => ({
        ref: n.key ?? n.id,
        url: n.webUrl ?? null,
        text: [n.summary, n.description].map((p) => clean(p)).filter(Boolean).join(' — '),
      })),
    },
    {
      id: 'comments',
      label: 'Comments',
      query: WORK_ITEM_COMMENTS,
      field: 'jiraWorkItemComments',
      variables: (ari) => ({ id: ari, since: COMMENT_WINDOW, first: PAGE_SIZE }),
      read: (data) => connectionNodes(data.jiraWorkItemComments, ['JiraWorkItemComment']).map((n) => ({
        ref: n.id,
        url: null,
        text: clean(n.content),
      })),
    },
    {
      id: 'goals',
      label: 'Goals',
      query: WORK_ITEM_GOALS,
      field: 'jiraWorkItemGoals',
      variables: (ari) => ({ id: ari, first: PAGE_SIZE }),
      read: (data) => connectionNodes(data.jiraWorkItemGoals, ['AtlassianGoal']).map((n) => ({
        ref: n.name ?? n.id,
        url: n.url ?? null,
        text: [n.name, n.description].map((p) => clean(p)).filter(Boolean).join(' — '),
      })),
    },
    {
      id: 'pullRequests',
      label: 'Linked pull requests',
      query: WORK_ITEM_DEV_ARTIFACTS,
      field: 'jiraWorkItemDevelopmentArtifacts',
      variables: (ari) => ({ id: ari, first: PAGE_SIZE }),
      read: (data) => connectionNodes(data.jiraWorkItemDevelopmentArtifacts, ['ExternalPullRequest']).map((n) => ({
        ref: n.title ?? n.id,
        url: n.url ?? null,
        text: [n.title, n.description].map((p) => clean(p)).filter(Boolean).join(' — '),
      })),
    },
  ];
  for (const persisted of PERSISTED_QUERIES) {
    const queryKey = queryKeys[persisted.id];
    if (!queryKey) continue;
    sources.push({
      id: persisted.id,
      label: 'Linked Confluence pages',
      query: CUSTOM_QUERY,
      field: 'customQuery',
      variables: (ari) => ({ queryKey, queryParams: { workItemAri: ari }, first: PAGE_SIZE }),
      read: (data) => customQueryObjects(data.customQuery)
        .filter((o) => o.__typename === 'ConfluencePage')
        .map((o) => ({ ref: o.title ?? o.id, url: o.webUrl ?? null, text: clean(o.title) })),
    });
  }
  return sources;
}

/**
 * Read every source for one work item.
 * Returns { ari, sources: [{ id, label, status: 'ok' | 'empty' | 'error', items, error? }] }.
 * `status: 'empty'` is also what a missing or ungranted scope looks like, so the panel says "nothing found or not
 * shared with ActPath" rather than "nothing exists".
 */
export async function gatherWorkItemContext({ request, ari, queryKeys = {}, skipRefs = [] }) {
  if (typeof request !== 'function') throw new TeamworkGraphError('No Teamwork Graph request function was given.');
  const skip = new Set(skipRefs.filter(Boolean));
  const results = await Promise.all(contextSources(queryKeys).map(async (source) => {
    try {
      const data = await runQuery(request, source.query, source.variables(ari));
      const items = source.read(data).filter((item) => item.text && !skip.has(item.ref));
      return { id: source.id, label: source.label, status: items.length ? 'ok' : 'empty', items };
    } catch (error) {
      return { id: source.id, label: source.label, status: 'error', items: [], error: String(error?.message ?? error) };
    }
  }));
  return { ari, sources: results };
}

/**
 * Description text for ActPath: the work item's own text first, then a clearly marked block of graph context,
 * capped so the total stays inside ActPath's limit. Returns { description, used } where `used` lists what
 * actually went in, for the panel's "Context used" line and the agent's answer.
 */
export function describeWithContext(baseText, context, { maxChars = MAX_CONTEXT_CHARS, perSource = MAX_ITEMS_PER_SOURCE } = {}) {
  const base = String(baseText ?? '').trim();
  const header = 'Context from Teamwork Graph (linked work, comments, goals and documents):';
  const used = [];
  const lines = [];
  // Whatever ActPath would cut off is not "used", so the budget is what is left after the work item's own text.
  let budget = Math.min(maxChars, ACTPATH_MAX_CHARS - base.length - header.length - 3);
  for (const source of context?.sources ?? []) {
    if (source.status !== 'ok') continue;
    let count = 0;
    for (const item of source.items.slice(0, perSource)) {
      const line = `- ${source.label}: ${item.text}`;
      if (line.length + 1 > budget) break;
      lines.push(line);
      budget -= line.length + 1;
      count += 1;
    }
    if (count) used.push({ id: source.id, label: source.label, count, refs: source.items.slice(0, count).map((i) => i.ref) });
  }
  if (!lines.length) return { description: base, used };
  const block = [header, ...lines].join('\n');
  return { description: base ? `${base}\n\n${block}` : block, used };
}

/** One-line human summary, e.g. "Used 3 comments, 1 related work item and 1 linked Confluence page from Teamwork Graph." */
export function summariseUsed(used) {
  if (!used?.length) return 'No extra context was found in Teamwork Graph for this work item.';
  const nouns = {
    relatedWorkItems: ['related work item', 'related work items'],
    comments: ['comment', 'comments'],
    goals: ['goal', 'goals'],
    pullRequests: ['linked pull request', 'linked pull requests'],
    linkedConfluencePages: ['linked Confluence page', 'linked Confluence pages'],
  };
  const parts = used.map((u) => {
    const [one, many] = nouns[u.id] ?? [u.label.toLowerCase(), u.label.toLowerCase()];
    return `${u.count} ${u.count === 1 ? one : many}`;
  });
  const list = parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0];
  return `Used ${list} from Teamwork Graph.`;
}
