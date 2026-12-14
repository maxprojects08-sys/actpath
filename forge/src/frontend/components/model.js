// Pure helpers behind the ActPath panels (Jira and Confluence). No React and no Forge imports, so they are unit-tested
// with `node --test` and shared by every panel: the same verdict looks and reads the same everywhere.

/** EUR-Lex consolidated text of Regulation (EU) 2024/1689, the version the legal graph cites. */
export const EURLEX_BASE = 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727';

/**
 * How each verdict label is shown. Colour is never the only signal: every badge carries its label as text, and
 * `meaning` is the plain-language sentence a screen reader (and everyone else) reads next to it.
 */
export const RISK_STYLES = {
  PROHIBITED: { appearance: 'removed', tone: 'error', short: 'Prohibited', meaning: 'This use is banned in the EU under Article 5.' },
  'POSSIBLY PROHIBITED': { appearance: 'removed', tone: 'error', short: 'Possibly prohibited', meaning: 'This use may be banned in the EU under Article 5. Check it before going further.' },
  'HIGH-RISK': { appearance: 'moved', tone: 'warning', short: 'High-risk', meaning: 'Strict duties apply before and while this system is used.' },
  TRANSPARENCY: { appearance: 'inprogress', tone: 'information', short: 'Transparency duties', meaning: 'People must be told they are dealing with AI or AI-made content.' },
  GPAI: { appearance: 'new', tone: 'discovery', short: 'General-purpose AI', meaning: 'Duties for general-purpose AI models apply.' },
  'NOT HIGH-RISK': { appearance: 'success', tone: 'success', short: 'Not high-risk', meaning: 'The high-risk duties do not apply to this use. General duties may still apply.' },
  MINIMAL: { appearance: 'success', tone: 'success', short: 'Minimal risk', meaning: 'No specific AI Act duties beyond the general ones apply.' },
};

const UNKNOWN_STYLE = { appearance: 'default', tone: 'information', short: 'Not classified', meaning: 'ActPath could not reach a verdict for this description.' };

export function riskStyle(label) {
  if (!label) return { ...UNKNOWN_STYLE, label: null };
  const key = String(label).toUpperCase();
  return { ...(RISK_STYLES[key] ?? { ...UNKNOWN_STYLE, short: String(label) }), label: key };
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "2027-12-02" -> "2 Dec 2027". Fixed English format so it reads the same in every locale and in tests. */
export function formatDate(iso) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso ?? ''));
  if (!match) return null;
  const month = MONTHS[Number(match[2]) - 1];
  return month ? `${Number(match[3])} ${month} ${match[1]}` : null;
}

export function plural(count, one, many = `${one}s`) {
  return `${count} ${count === 1 ? one : many}`;
}

/** "In 353 days", "Today", "12 days ago". */
export function relativeDays(days) {
  if (typeof days !== 'number' || Number.isNaN(days)) return null;
  if (days === 0) return 'today';
  if (days > 0) return `in ${plural(days, 'day')}`;
  return `${plural(-days, 'day')} ago`;
}

/** One sentence about the next date that matters, or null when nothing is upcoming. */
export function deadlineSentence(nextDeadline) {
  if (!nextDeadline?.date) return null;
  const when = formatDate(nextDeadline.date);
  const rel = relativeDays(nextDeadline.days);
  const count = nextDeadline.duty_count ?? 0;
  const what = count ? `${plural(count, 'duty', 'duties')} start` : 'Duties start';
  return `${what} on ${when}${rel ? `, ${rel}` : ''}.`;
}

/**
 * Group duties by the date they apply: everything already in force first, then each upcoming date in order,
 * then duties without a date. Each group has a stable id, a heading and an accessible one-line summary.
 */
export function groupDuties(duties) {
  const inForce = [];
  const byDate = new Map();
  const undated = [];
  for (const duty of duties ?? []) {
    if (duty.in_force) inForce.push(duty);
    else if (duty.applies_from) {
      if (!byDate.has(duty.applies_from)) byDate.set(duty.applies_from, []);
      byDate.get(duty.applies_from).push(duty);
    } else undated.push(duty);
  }
  const groups = [];
  if (inForce.length) groups.push({ id: 'in-force', status: 'in_force', heading: 'In force now', date: null, duties: inForce });
  for (const date of [...byDate.keys()].sort()) {
    groups.push({ id: `from-${date}`, status: 'upcoming', heading: `From ${formatDate(date) ?? date}`, date, duties: byDate.get(date) });
  }
  if (undated.length) groups.push({ id: 'undated', status: 'unspecified', heading: 'Date not fixed in the Act', date: null, duties: undated });
  return groups.map((g) => ({ ...g, summary: `${g.heading}: ${plural(g.duties.length, 'duty', 'duties')}` }));
}

/**
 * EUR-Lex link for a citation such as "Article 26(1)", "Articles 6(2), 113; Annex III" or "Annex III, point 4(a)".
 * Returns null for anything that is not an article or annex of Regulation (EU) 2024/1689 (for example the
 * Digital Omnibus, Regulation (EU) 2026/1744), so we never link a citation to the wrong act.
 */
export function eurlexUrlFor(citation) {
  const text = String(citation ?? '').trim();
  if (!text || /Regulation \(EU\) (?!2024\/1689)\d{4}\/\d+/i.test(text) || /^Original\b/i.test(text)) return null;
  const article = /^Articles?\s+(\d+)/i.exec(text);
  if (article) return `${EURLEX_BASE}#art_${article[1]}`;
  const annex = /^Annex\s+([IVXL]+)\b/i.exec(text);
  if (annex) return `${EURLEX_BASE}#anx_${annex[1].toUpperCase()}`;
  return null;
}

/**
 * Every source behind the result, deduplicated by article, in the order the reader meets them: the verdict's
 * legal basis, then the duties' articles. Each has `label` and `url` (null when we cannot link it safely).
 */
export function citationList(result) {
  const seen = new Map();
  const add = (label, url) => {
    const key = String(label ?? '').trim();
    if (!key || seen.has(key)) return;
    seen.set(key, { label: key, url: url ?? eurlexUrlFor(key) });
  };
  // The verdict's own basis first: the plain label names it ("… Article 6(2) and Annex III"), and the API may trim legal_basis.
  for (const ref of String(result?.verdict?.plain_label ?? '').match(/\b(?:Article \d+(?:\(\d+\))?|Annex [IVXL]+\b)/g) ?? []) add(ref, null);
  for (const basis of result?.verdict?.legal_basis ?? []) add(basis, null);
  for (const c of result?.citations ?? []) add(c.article, c.eurlex_url);
  for (const d of result?.duties ?? []) add(d.article, d.eurlex_url);
  return [...seen.values()];
}

/**
 * The same sources, compacted for display: one entry per article or annex ("Article 26: (1), (2), (4)"), linked
 * once, in reading order; citations we cannot link safely (other acts, historical wording) are kept as `other`.
 */
export function citationGroups(result) {
  const groups = new Map();
  const other = [];
  for (const { label, url } of citationList(result)) {
    const base = /^(Articles?\s+\d+|Annex\s+[IVXL]+)/i.exec(label);
    if (!url || !base) { other.push(label); continue; }
    const key = base[1].replace(/^Articles/i, 'Article');
    if (!groups.has(key)) groups.set(key, { label: key, url: eurlexUrlFor(key) ?? url, parts: [] });
    const rest = label.slice(base[0].length).trim();
    if (rest && /^(\(|,\s*point)/.test(rest) && !/[;]/.test(rest)) {
      const part = rest.replace(/^,\s*/, '');
      if (!groups.get(key).parts.includes(part)) groups.get(key).parts.push(part);
    }
  }
  return {
    linked: [...groups.values()].map((g) => ({ ...g, text: g.parts.length ? `${g.label}${g.parts[0].startsWith('(') ? '' : ', '}${g.parts.join(', ')}` : g.label })),
    other,
  };
}

/** The Annex III uses the result is based on, as short readable strings. */
export function annexUses(system) {
  return (system?.annex_iii_points ?? []).map((p) => ({
    code: p.point_code,
    label: `Annex III ${p.point_code}`,
    detail: p.area || p.title || null,
  }));
}

const ROLE_TEXT = { provider: 'Provider (you build or sell it)', deployer: 'Deployer (you use it)' };

export function roleText(role) {
  return ROLE_TEXT[role] ?? 'Role not confirmed';
}

/** "8 of 9 claims re-checked against legal graph 2026-12-01." */
export function provenanceSentence(provenance) {
  if (!provenance) return null;
  const { verified_claims: ok, total_claims: total, graph_version: version, as_of: asOf } = provenance;
  const parts = [];
  if (typeof ok === 'number' && typeof total === 'number' && total > 0) {
    parts.push(`${ok} of ${plural(total, 'claim')} re-checked against the legal graph${version ? ` (version ${version})` : ''}`);
  } else if (version) parts.push(`Legal graph version ${version}`);
  if (asOf) parts.push(`as of ${formatDate(asOf) ?? asOf}`);
  return parts.length ? `${parts.join(', ')}.` : null;
}

/**
 * Merge the facts of a chosen answer into what we already know. Later answers win, so changing your mind
 * on the same question replaces the earlier answer instead of stacking.
 */
export function mergeAnswers(previous, option) {
  return { ...(previous ?? {}), ...(option?.facts ?? {}) };
}

/** The payload the resolver expects ({role?, annexIiiPoints?, answers?}) from the accumulated answers. */
export function requestPayload(answers) {
  const rest = { ...(answers ?? {}) };
  const payload = {};
  if (rest.role) payload.role = rest.role;
  delete rest.role;
  if (Array.isArray(rest.annex_iii_points)) payload.annexIiiPoints = rest.annex_iii_points.length ? rest.annex_iii_points.join(',') : 'none';
  delete rest.annex_iii_points;
  if (Object.keys(rest).length) payload.answers = rest;
  return payload;
}

/** Human labels for answers already given, so the user can see (and undo) what they told us. */
export function answeredSummary(answers) {
  const out = [];
  for (const [key, value] of Object.entries(answers ?? {})) {
    if (key === 'role') out.push(roleText(value));
    else if (key === 'annex_iii_points') out.push(value?.length ? `Use: Annex III ${value.join(', ')}` : 'Use: none of the Annex III uses');
    else if (key === 'human_final_decision') out.push(value ? 'A person makes the final decision' : 'No person makes the final decision');
    else if (key === 'provides_gpai_model') out.push(value ? 'You provide the general-purpose model' : 'You do not provide the model');
    else out.push(`${key.replace(/_/g, ' ')}: ${Array.isArray(value) ? value.join(', ') || 'none' : String(value)}`);
  }
  return out;
}

/** Which screen to show for a resolver error: an empty page is not a failure, it is an empty state. */
export function errorKind(message) {
  const text = String(message ?? '').toLowerCase();
  if (/no (summary or description|text) to read/.test(text)) return 'empty';
  if (/did not answer in time|could not reach|http 5\d\d|try again/.test(text)) return 'retryable';
  return 'error';
}

/** Titles for the error box, by the error code the resolver sends (see ERROR_CODES in src/actpath.js). */
export const ERROR_TITLES = {
  api_not_found: 'The ActPath service is unavailable',
  api_server: 'The ActPath service had a problem',
  api_timeout: 'The ActPath service is taking too long',
  api_network: 'Forge could not reach the ActPath service',
  api_auth: 'The ActPath service refused the request',
  api_rejected: 'The ActPath service could not use this text',
  invalid_input: 'Something in the request needs fixing',
  not_found: 'Not found, or no permission to see it',
  forbidden: 'You do not have permission',
  site_error: 'Atlassian did not answer',
  forge_timeout: 'The check took too long',
  forge_auth: 'Access needs your approval',
  forge_error: 'The panel could not run the check',
  unknown: 'ActPath could not check this',
};

/**
 * A rejected invoke() never reached the resolver's own error handling: Forge stopped the function (25 s limit),
 * the user has not granted the app access yet, or the bridge failed. Turn it into a normal error response.
 */
export function bridgeErrorResponse(error) {
  const text = String(error?.message ?? error ?? '');
  if (/timed? ?out|timeout|took too long/i.test(text)) {
    return { ok: false, code: 'forge_timeout', retryable: true, error: 'Forge stopped the check after 25 seconds, usually because the ActPath service was starting up. Try again: the second check is normally fast.' };
  }
  if (/\b40[13]\b|unauthori[sz]ed|forbidden|consent|permission|authenticat/i.test(text)) {
    return { ok: false, code: 'forge_auth', retryable: true, error: 'This app needs your permission before it can read the content. Allow access when Atlassian asks, then try again.' };
  }
  return { ok: false, code: 'forge_error', retryable: true, error: 'The panel could not run the check in Forge. Reload the page and try again.' };
}

/**
 * Turn a resolver response ({ok, result} or {ok:false, error}) into one UI state:
 * idle | loading | empty | error | question | result | no-verdict.
 */
export function viewState(response) {
  if (!response) return { kind: 'idle' };
  if (response.ok === false || response.status === 'error') {
    const message = response.error || 'Something went wrong while checking this against the EU AI Act.';
    const kind = errorKind(message);
    if (kind === 'empty') return { kind: 'empty', message, retryable: false };
    const code = response.code && ERROR_TITLES[response.code] ? response.code : 'unknown';
    const retryable = typeof response.retryable === 'boolean' ? response.retryable : kind === 'retryable' || code === 'unknown';
    return { kind: 'error', message, code, title: ERROR_TITLES[code], retryable };
  }
  const result = response.result ?? response;
  if (result.status === 'needs_input' && result.question) return { kind: 'question', result };
  if (result.status === 'classified' && !result.verdict) return { kind: 'no-verdict', result };
  if (result.status === 'classified') return { kind: 'result', result };
  return { kind: 'error', message: 'ActPath returned an answer this panel does not understand.', retryable: true };
}

/** Risk levels in the order the register lists them: most serious first. */
export const RISK_ORDER = ['PROHIBITED', 'POSSIBLY PROHIBITED', 'HIGH-RISK', 'TRANSPARENCY', 'GPAI', 'NOT HIGH-RISK', 'MINIMAL'];

/**
 * Totals for the AI Act register across Jira and Confluence: one entry per risk level present, most serious first,
 * plus the grand total. Sources that failed count as zero.
 */
export function registerSummary(jira, confluence) {
  const counts = {};
  for (const source of [jira, confluence]) {
    if (!source?.ok) continue;
    for (const [label, n] of Object.entries(source.counts ?? {})) counts[label] = (counts[label] ?? 0) + n;
  }
  const order = (label) => { const i = RISK_ORDER.indexOf(label); return i === -1 ? RISK_ORDER.length : i; };
  const levels = Object.keys(counts).filter((l) => l !== 'unknown').sort((a, b) => order(a) - order(b))
    .map((label) => ({ label, count: counts[label], ...riskStyle(label) }));
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  return { total, levels };
}

/** Sort register rows: most serious risk first, then the nearest upcoming date. */
export function sortRegisterRows(rows) {
  const order = (label) => { const i = RISK_ORDER.indexOf(label); return i === -1 ? RISK_ORDER.length : i; };
  return [...(rows ?? [])].sort((a, b) => order(a.riskLabel) - order(b.riskLabel)
    || String(a.nextDeadline ?? '9999').localeCompare(String(b.nextDeadline ?? '9999')));
}

/** Position of a risk level in RISK_ORDER (unknown labels last), used as the table's sort value. */
export function riskRank(label) {
  const i = RISK_ORDER.indexOf(label);
  return i === -1 ? RISK_ORDER.length : i;
}

/** Register rows whose name (key, summary or page title) contains the search text, case-insensitive. */
export function filterRegisterRows(rows, query) {
  const q = String(query ?? '').trim().toLowerCase();
  if (!q) return rows ?? [];
  return (rows ?? []).filter((row) => [row.key, row.summary, row.title].some((v) => String(v ?? '').toLowerCase().includes(q)));
}

/**
 * Where the same list opens in the product's own search, which also exports to CSV and Excel
 * (Jira issue search: Export; Confluence search: filters). Relative to the site.
 */
export function productSearchUrl(kind, query) {
  if (!query) return null;
  return kind === 'issue' ? `/issues/?jql=${encodeURIComponent(query)}` : `/wiki/search?cql=${encodeURIComponent(query)}`;
}
