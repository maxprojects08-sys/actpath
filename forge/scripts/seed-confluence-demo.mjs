#!/usr/bin/env node
// Seed the Confluence part of the demo: realistic design pages for AI systems, each a different EU AI Act outcome.
//
//   node scripts/seed-confluence-demo.mjs --site your-site.atlassian.net --space ENGS          # dry run
//   node scripts/seed-confluence-demo.mjs --site your-site.atlassian.net --space ENGS --send   # create
//
// Creates (or finds, by title) a parent page "AI system designs" and one child page per system below.
// Uses ATLASSIAN_EMAIL / ATLASSIAN_API_TOKEN (or FORGE_EMAIL / FORGE_API_TOKEN). The token is never printed.

export const PARENT = {
  title: 'AI system designs',
  intro: 'Design pages for the AI systems we are planning. Open any page and use "EU AI Act check" in the byline to see its risk level, duties and the exact articles.',
};

/** Each page: title, the outcome we expect (for the demo script), and design sections. */
export const PAGES = [
  {
    title: 'Candidate ranking service',
    expect: 'Asks who built it, then HIGH-RISK (Annex III 4(a)) for a deployer',
    sections: {
      Overview: 'Our HR team will use an AI model that ranks job applicants\' CVs against each job description and shortlists the top candidates for interviews.',
      'Who uses it and who is affected': 'Recruiters use the ranked shortlist. Job applicants are ranked by the system.',
      'Human oversight': 'Recruiters review every shortlist and HR makes the final hiring decision.',
      Rollout: 'Pilot in the Barcelona office in Q2, then all EU offices.',
    },
  },
  {
    title: 'Customer support assistant',
    expect: 'TRANSPARENCY (Article 50) for a provider',
    sections: {
      Overview: 'We build a chatbot on our website that answers customer questions about orders and returns, using a third-party large language model.',
      'Who uses it and who is affected': 'Customers chat with it directly. Support agents take over difficult conversations.',
      Data: 'Order history and the public help centre articles.',
      Rollout: 'Web first, then the mobile app.',
    },
  },
  {
    title: 'Agent wellbeing monitor',
    expect: 'Asks who built it, then PROHIBITED (Article 5(1)(f), emotion recognition at work) for a deployer',
    sections: {
      Overview: 'We will use an AI tool that detects the emotions of our call-centre employees from their voice during calls, to flag stressed agents to team leads.',
      'Who uses it and who is affected': 'Team leads see the alerts. Call-centre employees are analysed during every call.',
      Rollout: 'Proposed for the Lisbon call centre.',
    },
  },
  {
    title: 'Loan pre-approval scoring',
    expect: 'Asks who built it, then HIGH-RISK (Annex III 5(b)) for a provider',
    sections: {
      Overview: 'Our bank builds an AI model that evaluates the creditworthiness of individual consumers applying for personal loans and sets their credit score.',
      'Who uses it and who is affected': 'Loan officers see the score. Consumers applying for a loan are scored.',
      'Human oversight': 'Loan officers can override the score with a written reason.',
    },
  },
  {
    title: 'Meeting notes summariser',
    expect: 'Asks who built it, then MINIMAL',
    sections: {
      Overview: 'Our internal tool uses an AI model to summarise meeting transcripts into action items for the team.',
      'Who uses it and who is affected': 'Employees who attended the meeting read the summary.',
      Data: 'Meeting transcripts from our video call tool, kept for 30 days.',
    },
  },
];

const escape = (text) => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** Confluence storage format for a design page: one heading and paragraph per section. */
export function storageFor(page) {
  return Object.entries(page.sections).map(([heading, text]) => `<h2>${escape(heading)}</h2><p>${escape(text)}</p>`).join('');
}

export function siteHost(site) {
  const host = String(site ?? '').replace(/^https?:\/\//, '').replace(/\/.*$/, '');
  if (!/^[a-z0-9-]+\.atlassian\.net$/i.test(host)) throw new Error('--site must look like your-site.atlassian.net');
  return host;
}

const arg = (argv, name) => { const i = argv.indexOf(name); return i >= 0 ? argv[i + 1] : undefined; };

async function main(argv) {
  const host = siteHost(arg(argv, '--site'));
  const spaceKey = String(arg(argv, '--space') ?? '').toUpperCase();
  if (!/^[A-Z0-9~]+$/.test(spaceKey)) throw new Error('Give --space KEY.');
  if (!argv.includes('--send')) {
    console.log(JSON.stringify({ host, spaceKey, parent: PARENT.title, pages: PAGES.map((p) => ({ title: p.title, expect: p.expect })) }, null, 2));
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
    if (!response.ok) throw new Error(`${init.method ?? 'GET'} ${path.split('?')[0]} -> HTTP ${response.status}: ${text.slice(0, 300)}`);
    return text ? JSON.parse(text) : null;
  };

  const spaces = await call(`/wiki/api/v2/spaces?keys=${encodeURIComponent(spaceKey)}`);
  const space = spaces.results?.[0];
  if (!space) throw new Error(`Space ${spaceKey} not found.`);

  const findPage = async (title) => (await call(`/wiki/api/v2/spaces/${space.id}/pages?title=${encodeURIComponent(title)}&limit=1`)).results?.[0];
  const ensurePage = async (title, storage, parentId) => {
    const existing = await findPage(title);
    if (existing) return { id: existing.id, created: false };
    const created = await call('/wiki/api/v2/pages', {
      method: 'POST',
      body: JSON.stringify({ spaceId: space.id, status: 'current', title, parentId, body: { representation: 'storage', value: storage } }),
    });
    return { id: created.id, created: true };
  };

  const parent = await ensurePage(PARENT.title, `<p>${escape(PARENT.intro)}</p>`, undefined);
  const out = [{ title: PARENT.title, ...parent }];
  for (const page of PAGES) out.push({ title: page.title, expect: page.expect, ...(await ensurePage(page.title, storageFor(page), parent.id)) });
  for (const row of out) console.log(`${row.created ? 'created' : 'exists '}  https://${host}/wiki/spaces/${spaceKey}/pages/${row.id}  ${row.title}${row.expect ? `  (${row.expect})` : ''}`);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main(process.argv.slice(2)).catch((error) => { console.error(error.message); process.exit(1); });
}
