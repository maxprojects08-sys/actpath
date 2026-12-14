// "Export obligations" for the Rovo agent and MCP tools: the duties of a classified AI system as a Markdown
// checklist grouped by the date each applies, with the exact article and EUR-Lex link, ready to paste into a
// Confluence page, a Jira description or a pull request. Everything in it comes from /api/forge/classify.
import { ActPathError, buildRequest, confirmedFacts } from '../actpath.js';

const DISCLAIMER = 'Legal information, not legal advice. Check the cited articles before relying on this result.';
const humanise = (id) => String(id).replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
// Keep user text from breaking the Markdown structure (headings, links, tables).
const clean = (text) => String(text ?? '').replace(/[\r\n]+/g, ' ').replace(/([\\`*_[\]<>|])/g, '\\$1').trim();

function dateHeading(group, asOf) {
  if (!group.date) return 'Date not yet set';
  if (group.inForce) return `In force now (since ${group.date})`;
  return `From ${group.date}${group.days !== null && group.days !== undefined ? ` (in ${group.days} days)` : ''}`;
}

/** Group duties by date: in force first, then by date ascending, then those without a date. */
export function groupByDate(duties, nextDeadline) {
  const groups = new Map();
  for (const duty of duties) {
    const key = duty.in_force ? `0|${duty.applies_from ?? ''}` : duty.applies_from ? `1|${duty.applies_from}` : '2|';
    if (!groups.has(key)) {
      groups.set(key, {
        date: duty.applies_from ?? null,
        inForce: Boolean(duty.in_force),
        days: nextDeadline?.date === duty.applies_from ? nextDeadline.days : null,
        duties: [],
      });
    }
    groups.get(key).duties.push(duty);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([, g]) => g);
}

/** The Markdown checklist for one classify result (status "classified"). Pure, for tests. */
/** Keep headings readable: cut long titles at a word boundary. */
export function shortTitle(text, max = 70) {
  const t = String(text).trim().replace(/\s+/g, ' ');
  if (t.length <= max) return t;
  const cut = t.slice(0, max);
  const at = cut.lastIndexOf(' ');
  return `${(at > 30 ? cut.slice(0, at) : cut).replace(/[\s,.;:]+$/, '')}…`;
}

export function checklistMarkdown(result, { title, sourceLine } = {}) {
  if (result?.status !== 'classified' || !result.verdict) throw new ActPathError('Answer the open question before exporting a checklist.', 400);
  const v = result.verdict;
  const system = result.system ?? {};
  const name = clean(shortTitle(title || system.title || 'AI system'));
  const points = (system.annex_iii_points ?? []).map((p) => `Annex III ${p.point_code}${p.title ? ` (${clean(p.title)})` : ''}`);
  const lines = [
    `# EU AI Act obligations: ${name}`,
    '',
    `**Verdict:** ${clean(v.label)}: ${clean(v.plain_label)}`,
    '',
    clean(v.why),
    '',
    `- **Role:** ${system.role ?? 'not confirmed'}`,
  ];
  if (points.length) lines.push(`- **Use:** ${points.join('; ')}`);
  if (sourceLine) lines.push(`- **Source:** ${sourceLine}`);
  if (result.provenance?.as_of) lines.push(`- **Checked as of:** ${result.provenance.as_of}`);
  lines.push('');

  const duties = result.duties ?? [];
  if (!duties.length) {
    lines.push('No duties returned for this role and use.', '');
  }
  for (const group of groupByDate(duties, result.next_deadline)) {
    lines.push(`## ${dateHeading(group, result.provenance?.as_of)}`, '');
    for (const d of group.duties) {
      const article = d.eurlex_url ? `[${clean(d.article)}](${d.eurlex_url})` : clean(d.article);
      lines.push(`- [ ] **${clean(d.title)}** (${article})${d.summary ? `: ${clean(d.summary)}` : ''}`);
    }
    lines.push('');
  }
  const listed = new Set(duties.map((d) => d.id));
  const more = (result.duty_ids ?? []).filter((id) => !listed.has(id));
  if (more.length) {
    lines.push(`## ${more.length} more ${more.length === 1 ? 'duty' : 'duties'}`, '');
    for (const id of more) lines.push(`- [ ] ${humanise(id)}`);
    lines.push('', '_Classify again in ActPath for the article and date of each of these._', '');
  } else if ((result.duty_count ?? 0) > duties.length) {
    lines.push(`_ActPath found ${result.duty_count} duties; the first ${duties.length} are listed._`, '');
  }
  if (result.next_deadline) {
    lines.push(`**Next deadline:** ${result.next_deadline.date}, when ${result.next_deadline.duty_count} ${result.next_deadline.duty_count === 1 ? 'duty starts' : 'duties start'}.`, '');
  }
  const p = result.provenance;
  if (p) lines.push(`_${p.verified_claims ?? '?'}/${p.total_claims ?? '?'} claims re-checked against the ActPath legal graph (${p.graph_version ?? 'unknown version'})._`, '');
  lines.push(`_${result.disclaimer ?? DISCLAIMER}_`);
  return `${lines.join('\n').replace(/\n{3,}/g, '\n\n').trim()}\n`;
}

/** Build the action handler; deps as in the what-if tool. */
export function makeExportChecklist({ classify, readIssue, readPage }) {
  return async function exportChecklist(payload = {}) {
    let description = payload.description;
    let title = payload.title;
    let sourceLine = null;
    let source = { kind: 'text' };
    if (!description || !String(description).trim()) {
      const issueKey = payload.issueKey || payload.context?.jira?.issueKey || payload.context?.jira?.issue?.key;
      const pageId = payload.pageId || payload.context?.confluence?.contentId || payload.context?.confluence?.content?.id;
      if (issueKey && readIssue) {
        const issue = await readIssue(issueKey);
        description = issue.text;
        title = title || issue.summary;
        sourceLine = `Jira work item ${issue.key}`;
        source = { kind: 'jira', issueKey: issue.key, summary: issue.summary };
      } else if (pageId && readPage) {
        const page = await readPage(pageId);
        description = page.text;
        title = title || page.title;
        sourceLine = `Confluence page ${page.id}`;
        source = { kind: 'confluence', pageId: page.id, title: page.title };
      } else {
        throw new ActPathError('Describe the AI system, give a work item key, or open the work item or page first.', 400);
      }
    }
    const request = buildRequest({ ...payload, description, title });
    const result = await classify(request);
    if (result.status !== 'classified') {
      const known = confirmedFacts(request);
      return {
        status: 'needs_input',
        source,
        question: result.question
          ? { ...result.question, options: (result.question.options ?? []).map((o) => ({ ...o, answersJson: JSON.stringify({ ...known, ...(o.facts ?? {}) }) })) }
          : null,
        howToAnswer: 'Ask the user this question, then call export-obligations-checklist again with the chosen option\'s "answersJson" exactly as given.',
        disclaimer: result.disclaimer ?? DISCLAIMER,
      };
    }
    const markdown = checklistMarkdown(result, { title, sourceLine });
    return {
      status: 'exported',
      source,
      verdict: result.verdict?.label,
      dutyCount: result.duty_count,
      markdown,
      howToShow: 'Show the markdown to the user as is, in a code block if they want to copy it.',
      answersJson: JSON.stringify(confirmedFacts(request)),
      disclaimer: result.disclaimer ?? DISCLAIMER,
    };
  };
}
