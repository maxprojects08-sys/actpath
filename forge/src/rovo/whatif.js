// "What if" for the Rovo agent and MCP tools: classify the same AI system twice, once as it is and once with
// one or more facts changed, and report what the change does to the verdict, the duties and the next deadline.
// Both runs go through the same graph-backed /api/forge/classify endpoint, so nothing here decides law.
import { ActPathError, buildRequest, confirmedFacts, parsePoints } from '../actpath.js';

const DISCLAIMER = 'Legal information, not legal advice. Check the cited articles before relying on this result.';
const MAX_LISTED = 25;

const TRUE_WORDS = new Set(['true', 'yes', 'y', '1', 'on']);
const FALSE_WORDS = new Set(['false', 'no', 'n', '0', 'off']);
const LIST_FACTS = new Set(['annex_iii_points', 'possible_prohibited_practices', 'exception_task_codes']);

function coerce(name, value) {
  if (LIST_FACTS.has(name)) {
    if (Array.isArray(value)) return value.map(String);
    return name === 'annex_iii_points' ? parsePoints(value) ?? [] : String(value).split(/[,;|]/).map((s) => s.trim()).filter(Boolean);
  }
  if (name === 'role') return String(value).trim().toLowerCase();
  if (typeof value === 'boolean' || value === null) return value;
  const text = String(value).trim().toLowerCase();
  if (TRUE_WORDS.has(text)) return true;
  if (FALSE_WORDS.has(text)) return false;
  if (name === 'human_final_decision' && (text === 'unknown' || text === 'null')) return null;
  return value;
}

/**
 * Read the change the user asked about. Accepts a JSON object ({"profiles_natural_persons": true}) or
 * "name=value" pairs separated by ";" or new lines ("role=provider; human_final_decision=no").
 */
export function parseChange(change) {
  if (change && typeof change === 'object' && !Array.isArray(change)) {
    return Object.fromEntries(Object.entries(change).map(([k, v]) => [k, coerce(k, v)]));
  }
  const text = String(change ?? '').trim();
  if (!text) throw new ActPathError('Say what should change, for example {"profiles_natural_persons": true} or role=provider.', 400);
  let entries;
  if (text.startsWith('{')) {
    let parsed;
    try { parsed = JSON.parse(text); } catch {
      throw new ActPathError('change must be a JSON object such as {"profiles_natural_persons": true}.', 400);
    }
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new ActPathError('change must be a JSON object such as {"profiles_natural_persons": true}.', 400);
    }
    entries = Object.entries(parsed);
  } else {
    entries = text.split(/[;\n]+/).map((pair) => pair.trim()).filter(Boolean).map((pair) => {
      const match = pair.match(/^([A-Za-z_]+)\s*[=:]\s*(.+)$/);
      if (!match) throw new ActPathError(`Could not read "${pair}". Use name=value, for example role=provider.`, 400);
      return [match[1], match[2]];
    });
  }
  if (!entries.length) throw new ActPathError('The change is empty. Name at least one fact to change.', 400);
  return Object.fromEntries(entries.map(([k, v]) => [k.trim(), coerce(k.trim(), v)]));
}

/** The second request: the baseline request with the changed facts applied on top. */
export function applyChange(baseRequest, change) {
  const after = { ...baseRequest, answers: { ...(baseRequest.answers ?? {}) } };
  for (const [name, value] of Object.entries(change)) {
    if (name === 'role') {
      if (value !== 'provider' && value !== 'deployer') throw new ActPathError('role must be "provider" or "deployer".', 400);
      after.role = value;
    } else if (name === 'annex_iii_points') {
      after.annex_iii_points = value;
    } else {
      after.answers[name] = value;
    }
  }
  if (!Object.keys(after.answers).length) delete after.answers;
  return after;
}

const humanise = (id) => String(id).replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());

function dutyMap(result) {
  const map = new Map();
  for (const duty of result.duties ?? []) {
    map.set(duty.id, { id: duty.id, title: duty.title, article: duty.article, url: duty.eurlex_url ?? null, appliesFrom: duty.applies_from ?? null });
  }
  // duty_ids, when the endpoint sends it, lists every duty, including those cut from the short "duties" list.
  for (const id of result.duty_ids ?? []) if (!map.has(id)) map.set(id, { id, title: humanise(id), article: null, url: null, appliesFrom: null });
  return map;
}

function isComplete(result) {
  if (Array.isArray(result.duty_ids)) return true;
  return (result.duties ?? []).length >= (result.duty_count ?? 0);
}

function snapshot(result) {
  return {
    label: result.verdict?.label ?? null,
    plainLabel: result.verdict?.plain_label ?? null,
    why: result.verdict?.why ?? null,
    role: result.system?.role ?? null,
    annexIiiPoints: (result.system?.annex_iii_points ?? []).map((p) => p.point_code),
    dutyCount: result.duty_count ?? (result.duties ?? []).length,
    nextDeadline: result.next_deadline ?? null,
  };
}

/** Compare two "classified" results from /api/forge/classify. Pure, so it is unit-tested without the network. */
export function compareResults(before, after) {
  const was = dutyMap(before);
  const now = dutyMap(after);
  const added = [...now.values()].filter((d) => !was.has(d.id));
  const removed = [...was.values()].filter((d) => !now.has(d.id));
  const b = snapshot(before);
  const a = snapshot(after);
  const comparison = {
    verdictChanged: b.label !== a.label,
    before: b,
    after: a,
    dutyCountChange: a.dutyCount - b.dutyCount,
    dutiesAdded: added.slice(0, MAX_LISTED),
    dutiesRemoved: removed.slice(0, MAX_LISTED),
    nextDeadlineChanged: (b.nextDeadline?.date ?? null) !== (a.nextDeadline?.date ?? null),
    complete: isComplete(before) && isComplete(after),
  };
  if (added.length > MAX_LISTED || removed.length > MAX_LISTED) comparison.listsTruncated = true;
  if (!comparison.complete) {
    comparison.note = 'Only the first duties of each result were compared; the duty counts are exact.';
  }
  return comparison;
}

/** A one-line summary the agent can lead with. */
export function headline(comparison, change) {
  const what = Object.entries(change).map(([k, v]) => `${k} = ${Array.isArray(v) ? v.join(', ') || 'none' : v}`).join(', ');
  const { before, after } = comparison;
  const verdict = comparison.verdictChanged
    ? `the verdict changes from ${before.label} to ${after.label}`
    : `the verdict stays ${after.label}`;
  const delta = comparison.dutyCountChange;
  const duties = delta === 0 ? 'the number of duties stays the same' : `${Math.abs(delta)} ${Math.abs(delta) === 1 ? 'duty' : 'duties'} ${delta > 0 ? 'more' : 'fewer'} (${before.dutyCount} → ${after.dutyCount})`;
  return `With ${what}, ${verdict}, ${duties}.`;
}

function pending(result, which, source, baseRequest, change) {
  const known = confirmedFacts(baseRequest);
  const options = (result.question?.options ?? []).map((o) => (which === 'before'
    ? { ...o, answersJson: JSON.stringify({ ...known, ...(o.facts ?? {}) }) }
    : { ...o, change: JSON.stringify({ ...change, ...(o.facts ?? {}) }) }));
  return {
    status: 'needs_input',
    which,
    source,
    question: result.question ? { ...result.question, options } : result.question,
    candidateUses: result.candidate_uses,
    howToAnswer: which === 'before'
      ? 'Ask the user this question about the system as it is today, then call compare-what-if again with the same change and the chosen option\'s "answersJson" exactly as given.'
      : 'Ask the user this question about the changed scenario, then call compare-what-if again with the chosen option\'s "change" exactly as given, keeping the same answersJson.',
    disclaimer: result.disclaimer ?? DISCLAIMER,
  };
}

/**
 * Build the action handler. deps.classify posts to /api/forge/classify; deps.readIssue and deps.readPage read the
 * Jira work item or Confluence page when the user is on one and gave no description.
 */
export function makeCompareWhatIf({ classify, readIssue, readPage }) {
  return async function compareWhatIf(payload = {}) {
    let source = { kind: 'text' };
    let description = payload.description;
    let title;
    if (!description || !String(description).trim()) {
      const issueKey = payload.issueKey || payload.context?.jira?.issueKey || payload.context?.jira?.issue?.key;
      const pageId = payload.pageId || payload.context?.confluence?.contentId || payload.context?.confluence?.content?.id;
      if (issueKey && readIssue) {
        const issue = await readIssue(issueKey);
        description = issue.text;
        source = { kind: 'jira', issueKey: issue.key, summary: issue.summary };
      } else if (pageId && readPage) {
        const page = await readPage(pageId);
        description = page.text;
        title = page.title;
        source = { kind: 'confluence', pageId: page.id, title: page.title };
      } else {
        throw new ActPathError('Describe the AI system, give a work item key, or open the work item or page first.', 400);
      }
    }
    const change = parseChange(payload.change ?? payload.changeJson);
    const baseRequest = buildRequest({ ...payload, description, title: payload.title ?? title });
    const afterRequest = applyChange(baseRequest, change);
    const [before, after] = await Promise.all([classify(baseRequest), classify(afterRequest)]);
    if (before.status !== 'classified') return pending(before, 'before', source, baseRequest, change);
    if (after.status !== 'classified') return pending(after, 'after', source, baseRequest, change);
    const comparison = compareResults(before, after);
    return {
      status: 'compared',
      source,
      change,
      headline: headline(comparison, change),
      ...comparison,
      provenance: { before: before.provenance ?? null, after: after.provenance ?? null },
      // Facts of the scenario, to classify or save it next without re-typing them.
      scenarioAnswersJson: JSON.stringify(confirmedFacts(afterRequest)),
      disclaimer: after.disclaimer ?? DISCLAIMER,
    };
  };
}
