// Forge entry points: the UI resolver for the Jira and Confluence panels, and one handler per Rovo/MCP action.
import * as resolverModule from '@forge/resolver';
import { ActPathError, userInputs, buildRequest, classify, forAgent, warmUp } from './actpath.js';
import { listClassified, readIssue, readSavedResult, saveResult } from './jira.js';
import { panelClassifyWithGraph, panelGraphContext, panelPublishFinding, panelWithdrawFinding } from './twg/index.js';
import { readPage } from './confluence.js';
import { bylineProperties, listClassifiedPages, readSavedPageResult, savePageResult } from './confluenceSave.js';
import { makeCompareWhatIf } from './rovo/whatif.js';
import { makeExportChecklist } from './rovo/checklist.js';

function failure(error) {
  const known = error instanceof ActPathError;
  if (!known) console.error('ActPath action failed', error);
  return {
    status: 'error',
    error: known ? error.message : 'Something went wrong while checking this against the EU AI Act. Try again in a moment.',
  };
}

const issueKeyFrom = (payload) => payload?.issueKey || payload?.context?.jira?.issueKey || payload?.context?.jira?.issue?.key;
const pageIdFrom = (payload) => payload?.pageId || payload?.context?.confluence?.contentId || payload?.context?.confluence?.content?.id;

// ---- Rovo agent and MCP actions --------------------------------------------------------------------------

export async function classifyAiSystem(payload) {
  try {
    const request = buildRequest(payload ?? {});
    return forAgent(await classify(request), { kind: 'text' }, request);
  } catch (error) { return failure(error); }
}

export async function classifyJiraIssue(payload) {
  try {
    const key = issueKeyFrom(payload);
    if (!key) throw new ActPathError('Which work item? Give a key such as AI-12, or open the work item first.', 400);
    const issue = await readIssue(key);
    const request = buildRequest({ ...userInputs(payload), description: issue.text });
    return forAgent(await classify(request), { kind: 'jira', issueKey: issue.key, summary: issue.summary }, request);
  } catch (error) { return failure(error); }
}

export async function classifyConfluencePage(payload) {
  try {
    const id = pageIdFrom(payload);
    if (!id) throw new ActPathError('Which page? Give a page ID, or open the page first.', 400);
    const page = await readPage(id);
    const request = buildRequest({ ...userInputs(payload), description: page.text });
    return forAgent(await classify(request), { kind: 'confluence', pageId: page.id, title: page.title }, request);
  } catch (error) { return failure(error); }
}

export async function saveClassificationToIssue(payload) {
  try {
    const key = issueKeyFrom(payload);
    if (!key) throw new ActPathError('Which work item should I save the result on?', 400);
    const issue = await readIssue(key);
    const request = buildRequest({ ...userInputs(payload), description: issue.text });
    const result = await classify(request);
    if (result.status !== 'classified') return forAgent(result, { kind: 'jira', issueKey: issue.key, summary: issue.summary }, request);
    const saved = await saveResult(issue, result, request);
    return {
      status: 'saved',
      issueKey: saved.issueKey,
      label: saved.label,
      verdict: result.verdict?.label,
      nextDeadline: result.next_deadline,
      searchWithJql: `aiActRisk = "${result.verdict?.label}"`,
      disclaimer: result.disclaimer,
    };
  } catch (error) { return failure(error); }
}

export async function listClassifiedIssues(payload) {
  try {
    return await listClassified({ projectKey: payload?.projectKey, riskLabel: payload?.riskLabel });
  } catch (error) { return failure(error); }
}

const runWhatIf = makeCompareWhatIf({ classify, readIssue, readPage });

export async function compareWhatIf(payload) {
  try {
    return await runWhatIf(payload ?? {});
  } catch (error) { return failure(error); }
}

const runExportChecklist = makeExportChecklist({ classify, readIssue, readPage });

export async function exportObligationsChecklist(payload) {
  try {
    return await runExportChecklist(payload ?? {});
  } catch (error) { return failure(error); }
}

// ---- UI resolver for the Jira issue panel and the Confluence byline panel --------------------------------

// @forge/resolver is CommonJS with `exports.default = Resolver`. Under "type": "module" the bundler hands a default
// import the whole exports object, so `new Resolver()` threw "is not a constructor" in production. Unwrap both shapes.
const Resolver = /** @type {any} */ (resolverModule).default?.default ?? /** @type {any} */ (resolverModule).default;
const uiResolver = new Resolver();

uiResolver.define('warmUp', async () => ({ ok: await warmUp() }));

uiResolver.define('issueState', async ({ context }) => {
  try {
    const key = context?.extension?.issue?.key;
    if (!key) throw new ActPathError('Open a work item to check it.', 400);
    return { ok: true, issueKey: key, saved: await readSavedResult(key) };
  } catch (error) { return { ok: false, ...failure(error) }; }
});

uiResolver.define('classifyIssue', async ({ payload, context }) => {
  try {
    const key = context?.extension?.issue?.key;
    if (!key) throw new ActPathError('Open a work item to check it.', 400);
    const issue = await readIssue(key);
    if (!issue.text.trim()) throw new ActPathError('This work item has no summary or description to read.', 400);
    const request = buildRequest({ ...userInputs(payload), description: issue.text });
    return { ok: true, issueKey: key, request, result: await classify(request) };
  } catch (error) { return { ok: false, ...failure(error) }; }
});

uiResolver.define('saveIssue', async ({ payload, context }) => {
  try {
    const key = context?.extension?.issue?.key;
    if (!key) throw new ActPathError('Open a work item to save the result.', 400);
    const issue = await readIssue(key);
    // Re-run the classification server-side, so what is saved is what the graph says now, not what the browser sent.
    const request = buildRequest({ ...userInputs(payload), description: issue.text });
    const result = await classify(request);
    const saved = await saveResult(issue, result, request);
    return { ok: true, saved, result };
  } catch (error) { return { ok: false, ...failure(error) }; }
});

uiResolver.define('classifyPage', async ({ payload, context }) => {
  try {
    const id = context?.extension?.content?.id;
    if (!id) throw new ActPathError('Open a page to check it.', 400);
    const page = await readPage(id);
    if (!page.text.trim()) throw new ActPathError('This page has no text to read.', 400);
    const request = buildRequest({ ...userInputs(payload), description: page.text });
    return { ok: true, pageId: page.id, title: page.title, request, result: await classify(request) };
  } catch (error) { return { ok: false, ...failure(error) }; }
});

uiResolver.define('pageState', async ({ context }) => {
  try {
    const id = context?.extension?.content?.id;
    if (!id) throw new ActPathError('Open a page to check it.', 400);
    return { ok: true, pageId: String(id), saved: await readSavedPageResult(id) };
  } catch (error) { return { ok: false, ...failure(error) }; }
});

uiResolver.define('savePage', async ({ payload, context }) => {
  try {
    const id = context?.extension?.content?.id;
    if (!id) throw new ActPathError('Open a page to save the result.', 400);
    const page = await readPage(id);
    // Re-run the classification server-side, so what is saved is what the graph says now, not what the browser sent.
    const request = buildRequest({ ...userInputs(payload), description: page.text });
    const result = await classify(request);
    const saved = await savePageResult(page, result, request);
    return { ok: true, saved, result };
  } catch (error) { return { ok: false, ...failure(error) }; }
});

// AI Act register (Jira global page): every work item and design page with a saved result. Each source fails
// on its own, so a site without Confluence still shows the Jira list.
uiResolver.define('registerList', async ({ payload }) => {
  const filter = { projectKey: payload?.projectKey || undefined, riskLabel: payload?.riskLabel || undefined };
  const settle = async (load) => {
    try { return { ok: true, ...(await load()) }; } catch (error) { return { ok: false, ...failure(error) }; }
  };
  const [jira, confluence] = await Promise.all([
    settle(() => listClassified(filter)),
    settle(() => listClassifiedPages({ riskLabel: filter.riskLabel })),
  ]);
  return { ok: true, jira, confluence };
});

/** dynamicProperties of the Confluence byline item: "AI Act: High-risk" once a result is saved on the page. */
export async function pageBylineProperties(payload) {
  return bylineProperties(payload);
}

// ---- Teamwork Graph (see ./twg): context around the work item, and publishing the finding into the graph ----
// Each helper re-reads the work item as the current user; only the key comes from the open panel.

uiResolver.define('graphContext', async ({ context }) => panelGraphContext({ context }));
uiResolver.define('publishFinding', async ({ payload, context }) => panelPublishFinding({ ...(payload ?? {}), context, issueKey: undefined }));
uiResolver.define('classifyWithGraph', async ({ payload, context }) => panelClassifyWithGraph({ context, answers: payload?.answers }));
uiResolver.define('withdrawFinding', async ({ context }) => panelWithdrawFinding({ context }));

export const resolver = uiResolver.getDefinitions();

export { classifyJiraIssueWithContext, publishFindingToGraph, onConnectionChange as twgOnConnectionChange } from './twg/index.js';
