#!/usr/bin/env node
// Register ActPath's persisted Teamwork Graph Cypher queries for this app and print the Forge variables to set.
//
//   node scripts/register-twg-queries.mjs --site your-site.atlassian.net          # dry run: prints the requests
//   node scripts/register-twg-queries.mjs --site your-site.atlassian.net --send   # registers them
//
// --send authenticates with ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN from the environment (falls back to FORGE_EMAIL
// and FORGE_API_TOKEN). The caller must be a contributor on the app. The token is never printed or written anywhere.
// Atlassian does not document the auth scheme of this endpoint; if Basic auth is refused, register the same Cypher
// in the TWG Labs Query Builder ("Saved queries" tab), which returns the same queryKey.
// Docs: https://developer.atlassian.com/platform/teamwork-graph/persisted-cypher-queries/

import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { PERSISTED_QUERIES } from '../src/twg/queries.js';

const here = dirname(fileURLToPath(import.meta.url));

export function appIdFromManifest(text) {
  const match = text.match(/^\s*id:\s*['"]?(ari:cloud:ecosystem::app\/[0-9a-f-]{36})['"]?\s*$/m);
  if (!match) throw new Error('No app id in manifest.yml. Run `forge register` first.');
  if (/\/0{8}-0{4}-0{4}-0{4}-0{12}$/.test(match[1])) throw new Error('manifest.yml still has the placeholder app id. Run `forge register` first.');
  return match[1];
}

export function registrationRequests(site, appId) {
  const host = String(site ?? '').replace(/^https?:\/\//, '').replace(/\/.*$/, '');
  if (!/^[a-z0-9-]+\.(atlassian\.net|jira\.com)$/i.test(host)) throw new Error('--site must look like your-site.atlassian.net');
  return PERSISTED_QUERIES.map((q) => ({
    query: q,
    url: `https://${host}/gateway/api/twg/cypher-queries`,
    body: { appId, name: q.name, cypher: q.cypher, paramsSchema: q.paramsSchema },
  }));
}

async function main(argv) {
  const site = argv[argv.indexOf('--site') + 1];
  const send = argv.includes('--send');
  const appId = appIdFromManifest(readFileSync(join(here, '..', 'manifest.yml'), 'utf8'));
  const requests = registrationRequests(argv.includes('--site') ? site : undefined, appId);
  if (!send) {
    for (const r of requests) console.log(`POST ${r.url}\n${JSON.stringify(r.body, null, 2)}\n`);
    console.log('Dry run. Add --send to register.');
    return;
  }
  const email = process.env.ATLASSIAN_EMAIL ?? process.env.FORGE_EMAIL;
  const token = process.env.ATLASSIAN_API_TOKEN ?? process.env.FORGE_API_TOKEN;
  if (!email || !token) throw new Error('Set ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN (or FORGE_EMAIL and FORGE_API_TOKEN).');
  const auth = `Basic ${Buffer.from(`${email}:${token}`).toString('base64')}`;
  for (const r of requests) {
    const response = await fetch(r.url, {
      method: 'POST',
      headers: { Authorization: auth, 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(r.body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.queryKey) {
      console.error(`${r.query.name}: HTTP ${response.status} ${data?.code ?? data?.message ?? ''}`.trim());
      process.exitCode = 1;
      continue;
    }
    console.log(`${r.query.name}: queryKey ${data.queryKey} (version ${data.version ?? '?'}, ${data.status ?? 'registered'})`);
    console.log(`  forge variables set ${r.query.envVar} ${data.queryKey}`);
  }
  console.log('Allow about a minute before the first run; until then customQuery answers QUERY_NOT_FOUND.');
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  main(process.argv.slice(2)).catch((error) => { console.error(error.message); process.exit(1); });
}
