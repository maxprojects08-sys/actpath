// Client for the ActPath graph API and the helpers that turn its answer into agent and Jira text.
import { fetch } from '@forge/api';
import { kvs } from '@forge/kvs';
import { createHash } from 'node:crypto';

export const API_ORIGIN = 'https://actpath-eu.vercel.app';
// UI resolvers get 25 s in total, so a first try and one retry must fit inside it.
const TIMEOUT_MS = 12000;
const RETRY_TIMEOUT_MS = 10000;

export class ActPathError extends Error {
  /**
   * @param {string} message plain-language text the panel or agent shows as is
   * @param {number} [status] HTTP-like status
   * @param {string} [code] what failed, so the panel can pick its title and action (see ERROR_CODES)
   */
  constructor(message, status, code) {
    super(message);
    this.name = 'ActPathError';
    this.status = status;
    this.code = code ?? codeForStatus(status);
  }
}

/**
 * Error codes shared with the panels. `api_*` codes are failures of the ActPath API itself; the others come from
 * the input or from Jira and Confluence.
 */
export const ERROR_CODES = {
  api_not_found: { retryable: true },
  api_server: { retryable: true },
  api_timeout: { retryable: true },
  api_network: { retryable: true },
  api_auth: { retryable: false },
  api_rejected: { retryable: false },
  invalid_input: { retryable: false },
  not_found: { retryable: false },
  forbidden: { retryable: false },
  site_error: { retryable: true },
  unknown: { retryable: true },
};

function codeForStatus(status) {
  if (status === 400 || status === 422) return 'invalid_input';
  if (status === 404) return 'not_found';
  if (status === 401 || status === 403) return 'forbidden';
  if (typeof status === 'number' && status >= 500) return 'site_error';
  return 'unknown';
}

/** The ActPath API answered with an HTTP error: say which kind, in words a panel user can act on. */
export function apiHttpError(status, serverMessage) {
  if (status === 404) {
    return new ActPathError('The ActPath service did not answer at its usual address (HTTP 404). It may be redeploying. Nothing is wrong with your content. Try again in a few minutes.', 404, 'api_not_found');
  }
  if (status === 401 || status === 403) {
    return new ActPathError(`The ActPath service refused this app's request (HTTP ${status}). An admin needs to check the app's access to ActPath.`, status, 'api_auth');
  }
  if (status === 429) {
    return new ActPathError('The ActPath service is busy right now (HTTP 429). Wait a minute and try again.', 429, 'api_server');
  }
  if (status >= 500) {
    return new ActPathError(`The ActPath service had a problem on its side (HTTP ${status}). Try again in a moment.`, status, 'api_server');
  }
  return new ActPathError(serverMessage ?? `The ActPath service could not use this request (HTTP ${status}).`, status, 'api_rejected');
}

async function call(path, { method = 'GET', body, timeoutMs = TIMEOUT_MS } = {}) {
  const controller = typeof AbortController === 'function' ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const response = await fetch(`${API_ORIGIN}${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller?.signal,
    });
    const text = await response.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch { data = null; }
    if (!response.ok) {
      throw apiHttpError(response.status, data?.error?.message);
    }
    return data;
  } catch (error) {
    if (error instanceof ActPathError) throw error;
    if (error?.name === 'AbortError') {
      throw new ActPathError(`The ActPath service did not answer within ${Math.round(timeoutMs / 1000)} seconds. It may be starting up. Try again.`, 504, 'api_timeout');
    }
    throw new ActPathError('Forge could not connect to the ActPath service. Check that the app is allowed to reach actpath-eu.vercel.app, then try again.', 502, 'api_network');
  } finally {
    if (timer) clearTimeout(timer);
  }
}

/** Wake the serverless API while the user reads the panel, so the first classification is fast. */
export async function warmUp() {
  try { await call('/api/health'); return true; } catch { return false; }
}

const ROLES = new Set(['provider', 'deployer']);

/** Build the classify request from tool inputs. Strings only, since Rovo and MCP pass strings. */
export function buildRequest({ description, title, role, annexIiiPoints, answers, answersJson, asOf }) {
  if (!description || !String(description).trim()) throw new ActPathError('There is no description of the AI system to classify.', 400);
  const request = { description: String(description).slice(0, 10000) };
  if (title) request.title = String(title).slice(0, 255);
  const cleanRole = role ? String(role).trim().toLowerCase() : '';
  if (cleanRole) {
    if (!ROLES.has(cleanRole)) throw new ActPathError('role must be "provider" or "deployer".', 400);
    request.role = cleanRole;
  }
  const points = parsePoints(annexIiiPoints);
  if (points !== null) request.annex_iii_points = points;
  let parsed = answers ?? {};
  if (answersJson && String(answersJson).trim()) {
    try { parsed = { ...parsed, ...JSON.parse(String(answersJson)) }; } catch {
      throw new ActPathError('answersJson must be a JSON object, for example {"human_final_decision": true}.', 400);
    }
  }
  if (parsed && typeof parsed === 'object' && !Array.isArray(parsed) && Object.keys(parsed).length) {
    const rest = { ...parsed };
    if (rest.role && !request.role) request.role = rest.role;
    delete rest.role;
    if (Array.isArray(rest.annex_iii_points) && request.annex_iii_points === undefined) request.annex_iii_points = rest.annex_iii_points;
    delete rest.annex_iii_points;
    if (Object.keys(rest).length) request.answers = rest;
  }
  if (asOf && String(asOf).trim()) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(asOf).trim())) throw new ActPathError('asOf must be a date like 2027-08-02.', 400);
    request.as_of = String(asOf).trim();
  }
  return request;
}

export function parsePoints(value) {
  if (value === undefined || value === null) return null;
  if (Array.isArray(value)) return value.map(String);
  const text = String(value).trim();
  if (!text) return null;
  if (/^none$/i.test(text)) return [];
  return text.replace(/annex\s*iii\s*(?:point\s*)?/gi, ' ').split(/[,;\s]+/).map((code) => code.trim()).filter(Boolean);
}

const RETRYABLE = new Set(['api_timeout', 'api_network', 'api_server']);

// Classification results are cached in app storage for a few hours, keyed by a hash of the exact request (text,
// role, answers, date). Opening the panel again, saving after a check and the byline all reuse it, so the
// ActPath API is called once per distinct question. Only the hash and the answer are stored, never the text.
export const CACHE_TTL_MS = 6 * 60 * 60 * 1000;
let cacheStore = { get: (key) => kvs.get(key), set: (key, value) => kvs.set(key, value) };

/** Replace the cache store (tests), or pass null to turn the cache off. */
export function setClassifyCache(store) { cacheStore = store; }

function sortKeys(value) {
  if (Array.isArray(value)) return value.map(sortKeys);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map((k) => [k, sortKeys(value[k])]));
  }
  return value;
}

export function classifyCacheKey(request) {
  const canonical = JSON.stringify(sortKeys(request ?? {}));
  return `classify:v1:${createHash('sha256').update(canonical).digest('hex')}`;
}

async function cacheRead(key, now) {
  if (!cacheStore) return null;
  try {
    const entry = await cacheStore.get(key);
    return entry && typeof entry.at === 'number' && now - entry.at < CACHE_TTL_MS ? entry.result : null;
  } catch { return null; }
}

async function cacheWrite(key, result, now) {
  if (!cacheStore || !result || !['classified', 'needs_input'].includes(result.status)) return;
  try { await cacheStore.set(key, { at: now, result }); } catch { /* a cache miss next time is fine */ }
}

export async function classify(request, { now = Date.now(), fresh = false } = {}) {
  const key = classifyCacheKey(request);
  if (!fresh) {
    const cached = await cacheRead(key, now);
    if (cached) return cached;
  }
  let result;
  try {
    result = await call('/api/forge/classify', { method: 'POST', body: request });
  } catch (error) {
    // A cold serverless start or a dropped connection: one retry, since the call is read-only.
    if (error instanceof ActPathError && RETRYABLE.has(error.code) && error.status !== 429) {
      result = await call('/api/forge/classify', { method: 'POST', body: request, timeoutMs: RETRY_TIMEOUT_MS });
    } else throw error;
  }
  await cacheWrite(key, result, now);
  return result;
}

const LABEL_SLUG = { 'HIGH-RISK': 'high-risk', PROHIBITED: 'prohibited', 'POSSIBLY PROHIBITED': 'prohibited' };

/** The Jira label for a verdict, e.g. aiact-high-risk. */
export function labelFor(verdictLabel) {
  if (!verdictLabel) return null;
  const slug = LABEL_SLUG[verdictLabel] ?? String(verdictLabel).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  return slug ? `aiact-${slug}` : null;
}

/** What is stored on the work item as the searchable issue property. */
export function issueProperty(result, request) {
  return {
    riskLabel: result.verdict?.label ?? null,
    plainLabel: result.verdict?.plain_label ?? null,
    role: result.system?.role ?? null,
    annexIiiPoints: (result.system?.annex_iii_points ?? []).map((p) => p.point_code).join(',') || null,
    nextDeadline: result.next_deadline?.date ?? null,
    dutyCount: result.duty_count ?? 0,
    articles: (result.citations ?? []).map((c) => c.article),
    graphVersion: result.provenance?.graph_version ?? null,
    classifiedOn: result.provenance?.as_of ?? new Date().toISOString().slice(0, 10),
    request: { role: request.role ?? null, annex_iii_points: request.annex_iii_points ?? null, answers: request.answers ?? null },
  };
}

/**
 * The facts already confirmed for this system, as one object: role, Annex III points and answers. Accepts a
 * classify request ({role, annex_iii_points, answers}) or raw action inputs ({role, annexIiiPoints, answersJson}).
 */
export function confirmedFacts(input) {
  if (!input || typeof input !== 'object') return {};
  let request = input;
  if (!('answers' in input) && !('annex_iii_points' in input)) {
    try { request = buildRequest({ ...input, description: 'x' }); } catch { return {}; }
  }
  const facts = { ...(request.answers ?? {}) };
  if (request.role) facts.role = request.role;
  if (Array.isArray(request.annex_iii_points)) facts.annex_iii_points = request.annex_iii_points;
  return facts;
}

/**
 * A short answer for a Rovo agent or MCP client: verdict, duties with dates and articles, or the question to ask.
 * With the request, every answer option carries a ready answersJson (earlier answers plus that option), and a
 * classified result carries the answersJson to reuse for follow-ups, so the agent never has to merge JSON itself.
 */
export function forAgent(result, source, request) {
  const known = request ? confirmedFacts(request) : null;
  const out = {
    status: result.status,
    source: source ?? undefined,
    system: result.system,
    disclaimer: result.disclaimer,
  };
  if (result.status === 'needs_input') {
    out.question = known && result.question
      ? {
        ...result.question,
        options: (result.question.options ?? []).map((o) => ({ ...o, answersJson: JSON.stringify({ ...known, ...(o.facts ?? {}) }) })),
      }
      : result.question;
    out.candidateUses = result.candidate_uses;
    out.howToAnswer = known
      ? 'Ask the user this question in plain words and offer the options by their labels. When they choose, call the same tool again with that option\'s "answersJson" exactly as given.'
      : 'Ask the user this question in plain words, then call the same tool again with the chosen option\'s "facts" as answersJson.';
    return out;
  }
  out.verdict = result.verdict;
  out.duties = (result.duties ?? []).map((d) => ({
    title: d.title, summary: d.summary, article: d.article, url: d.eurlex_url, appliesFrom: d.applies_from, inForce: d.in_force,
  }));
  out.dutyCount = result.duty_count;
  out.nextDeadline = result.next_deadline;
  out.candidateUses = result.candidate_uses?.length ? result.candidate_uses : undefined;
  out.provenance = result.provenance;
  if (known && Object.keys(known).length) out.answersJson = JSON.stringify(known);
  return out;
}

/** The Jira comment written when a result is saved, as ADF. */
export function commentAdf(result) {
  const text = (value, marks) => ({ type: 'text', text: String(value), ...(marks ? { marks } : {}) });
  const link = (value, href) => text(value, [{ type: 'link', attrs: { href } }]);
  const paragraph = (...content) => ({ type: 'paragraph', content });
  const v = result.verdict;
  const content = [
    paragraph(text('EU AI Act check (ActPath): ', [{ type: 'strong' }]), text(`${v?.label ?? 'No verdict'}${v?.plain_label ? ` · ${v.plain_label}` : ''}`)),
  ];
  if (v?.why) content.push(paragraph(text(v.why)));
  const role = result.system?.role;
  const points = (result.system?.annex_iii_points ?? []).map((p) => `Annex III ${p.point_code}`).join(', ');
  content.push(paragraph(text(`Role: ${role ?? 'not confirmed'}${points ? ` · Use: ${points}` : ''}`)));
  const duties = result.duties ?? [];
  if (duties.length) {
    content.push({
      type: 'bulletList',
      content: duties.map((d) => ({
        type: 'listItem',
        content: [paragraph(
          text(`${d.title} `),
          d.eurlex_url ? link(d.article, d.eurlex_url) : text(d.article),
          ...(d.applies_from ? [text(d.in_force ? ` · in force since ${d.applies_from}` : ` · applies from ${d.applies_from}`)] : []),
        )],
      })),
    });
    if (result.duty_count > duties.length) content.push(paragraph(text(`and ${result.duty_count - duties.length} more duties.`)));
  }
  const p = result.provenance;
  if (p) content.push(paragraph(text(`${p.verified_claims}/${p.total_claims} claims re-checked against the legal graph (${p.graph_version}). ${result.disclaimer}`, [{ type: 'em' }])));
  return { type: 'doc', version: 1, content };
}
