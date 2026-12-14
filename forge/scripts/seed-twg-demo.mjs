#!/usr/bin/env node
// Seed the Teamwork Graph demo scenario on a Jira + Confluence site (see TEAMWORK_GRAPH.md, "Demo").
//
//   node scripts/seed-twg-demo.mjs --site your-site.atlassian.net --project PLAT --space MSD          # dry run
//   node scripts/seed-twg-demo.mjs --site your-site.atlassian.net --project PLAT --space MSD --send   # create
//
// Creates, or finds when they already exist (label actpath-demo):
//   - an epic "Hiring assistant" whose description says the team builds an AI that ranks job applicants;
//   - a story under it, "Train the scoring model for the new ranking service", which alone says nothing about people;
//   - a comment on the story: "HR makes the final decision on every candidate.";
//   - a Confluence page "Candidate ranking model spec" linking the story, and a remote link from the story to it.
// Uses ATLASSIAN_EMAIL / ATLASSIAN_API_TOKEN (or FORGE_EMAIL / FORGE_API_TOKEN). The token is never printed.

export const LABEL = 'actpath-demo';
export const DEMO = {
  epic: {
    summary: 'Hiring assistant',
    description: 'We build an AI that ranks job applicants for our HR team, so recruiters see the strongest CVs first.',
  },
  story: {
    summary: 'Train the scoring model for the new ranking service',
    description: 'Train and evaluate the scoring model, then expose it behind the ranking service API.',
  },
  comment: 'HR makes the final decision on every candidate.',
  page: {
    title: 'Candidate ranking model spec',
    body: 'The candidate ranking model scores CVs against the job description. Recruiters review the ranked list.',
  },
};

export const adf = (text) => ({ type: 'doc', version: 1, content: [{ type: 'paragraph', content: [{ type: 'text', text }] }] });

export function siteHost(site) {
  const host = String(site ?? '').replace(/^https?:\/\//, '').replace(/\/.*$/, '');
  if (!/^[a-z0-9-]+\.atlassian\.net$/i.test(host)) throw new Error('--site must look like your-site.atlassian.net');
  return host;
}

function arg(argv, name) {
  const i = argv.indexOf(name);
  return i >= 0 ? argv[i + 1] : undefined;
}

async function main(argv) {
  const host = siteHost(arg(argv, '--site'));
  const project = String(arg(argv, '--project') ?? '').toUpperCase();
  const spaceKey = String(arg(argv, '--space') ?? '').toUpperCase();
  if (!/^[A-Z][A-Z0-9_]+$/.test(project) || !/^[A-Z0-9~]+$/.test(spaceKey)) throw new Error('Give --project KEY and --space KEY.');
  const send = argv.includes('--send');
  if (!send) {
    console.log(JSON.stringify({ host, project, spaceKey, label: LABEL, ...DEMO }, null, 2));
    console.log('Dry run. Add --send to create.');
    return;
  }
  const email = process.env.ATLASSIAN_EMAIL ?? process.env.FORGE_EMAIL;
  const token = process.env.ATLASSIAN_API_TOKEN ?? process.env.FORGE_API_TOKEN;
  if (!email || !token) throw new Error('Set ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN (or FORGE_EMAIL and FORGE_API_TOKEN).');
  const auth = `Basic ${Buffer.from(`${email}:${token}`).toString('base64')}`;
  const call = async (path, init = {}) => {
    const response = await fetch(`https://${host}${path}`, {
      ...init,
      headers: { Authorization: auth, Accept: 'application/json', 'Content-Type': 'application/json', ...(init.headers ?? {}) },
    });
    const text = await response.text();
    const data = text ? JSON.parse(text) : null;
    if (!response.ok) throw new Error(`${init.method ?? 'GET'} ${path.split('?')[0]}: HTTP ${response.status} ${JSON.stringify(data?.errors ?? data?.errorMessages ?? data?.message ?? '').slice(0, 300)}`);
    return data;
  };

  const types = await call(`/rest/api/3/issue/createmeta/${project}/issuetypes`);
  const list = types.issueTypes ?? types.values ?? [];
  const epicType = list.find((t) => t.hierarchyLevel === 1 && /epic/i.test(t.name)) ?? list.find((t) => t.hierarchyLevel === 1);
  const storyType = list.find((t) => t.hierarchyLevel === 0 && /story|historia/i.test(t.name)) ?? list.find((t) => t.hierarchyLevel === 0);
  if (!epicType || !storyType) throw new Error(`${project} has no epic or standard issue type.`);

  const findOrCreate = async (summary, fields) => {
    const jql = `project = ${project} AND labels = ${LABEL} AND summary ~ "\\"${summary}\\""`;
    const found = await call(`/rest/api/3/search/jql?jql=${encodeURIComponent(jql)}&fields=summary`);
    const hit = (found.issues ?? []).find((i) => i.fields.summary === summary);
    if (hit) return { key: hit.key, id: hit.id, created: false };
    const made = await call('/rest/api/3/issue', { method: 'POST', body: JSON.stringify({ fields: { project: { key: project }, summary, labels: [LABEL], ...fields } }) });
    return { key: made.key, id: made.id, created: true };
  };

  const epic = await findOrCreate(DEMO.epic.summary, { issuetype: { id: epicType.id }, description: adf(DEMO.epic.description) });
  const story = await findOrCreate(DEMO.story.summary, { issuetype: { id: storyType.id }, description: adf(DEMO.story.description), parent: { key: epic.key } });

  const comments = await call(`/rest/api/3/issue/${story.key}/comment?maxResults=100`);
  const hasComment = (comments.comments ?? []).some((c) => JSON.stringify(c.body).includes(DEMO.comment));
  if (!hasComment) await call(`/rest/api/3/issue/${story.key}/comment`, { method: 'POST', body: JSON.stringify({ body: adf(DEMO.comment) }) });

  const spaces = await call(`/wiki/api/v2/spaces?keys=${encodeURIComponent(spaceKey)}`);
  const space = spaces.results?.[0];
  if (!space) throw new Error(`Confluence space ${spaceKey} not found.`);
  const pages = await call(`/wiki/api/v2/spaces/${space.id}/pages?title=${encodeURIComponent(DEMO.page.title)}`);
  const storyUrl = `https://${host}/browse/${story.key}`;
  let page = pages.results?.[0];
  if (!page) {
    const html = `<p>${DEMO.page.body}</p><p>Work item: <a href="${storyUrl}">${story.key}</a></p>`;
    page = await call('/wiki/api/v2/pages', {
      method: 'POST',
      body: JSON.stringify({ spaceId: space.id, status: 'current', title: DEMO.page.title, body: { representation: 'storage', value: html } }),
    });
  }
  const pageUrl = `https://${host}/wiki${page._links?.webui ?? `/spaces/${spaceKey}/pages/${page.id}`}`;
  await call(`/rest/api/3/issue/${story.key}/remotelink`, {
    method: 'POST',
    body: JSON.stringify({
      globalId: `actpath-demo-confluence-page-${page.id}`,
      relationship: 'Wiki Page',
      object: { url: pageUrl, title: DEMO.page.title },
    }),
  });

  console.log(`Epic ${epic.key}${epic.created ? ' (created)' : ''}: https://${host}/browse/${epic.key}`);
  console.log(`Story ${story.key}${story.created ? ' (created)' : ''}: ${storyUrl}`);
  console.log(`Comment ${hasComment ? 'already there' : 'added'}`);
  console.log(`Page ${page.id}: ${pageUrl}`);
}

if (process.argv[1] && new URL(import.meta.url).pathname === process.argv[1]) {
  main(process.argv.slice(2)).catch((error) => { console.error(error.message); process.exit(1); });
}
