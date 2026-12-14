#!/usr/bin/env node
// After "Save to work item" in the Jira panel, checks what ActPath wrote, through the Jira REST API.
// Usage:
//   ATLASSIAN_EMAIL=... ATLASSIAN_API_TOKEN=... node check-jira.mjs <issueKey> [expectedLabel]
//   SITE defaults to one-atlas-swun.atlassian.net. expectedLabel defaults to HIGH-RISK.
// Checks: the issue property actpath-classification, the aiact-* label, an ActPath comment,
// and that JQL aiActRisk = "<label>" finds the issue. Read-only. Never prints the token.
const site = process.env.SITE || 'one-atlas-swun.atlassian.net';
const [issueKey, expected = 'HIGH-RISK'] = process.argv.slice(2);
const { ATLASSIAN_EMAIL: email, ATLASSIAN_API_TOKEN: token } = process.env;
if (!issueKey || !email || !token) {
  console.error('Usage: ATLASSIAN_EMAIL=... ATLASSIAN_API_TOKEN=... node check-jira.mjs <issueKey> [expectedLabel]');
  process.exit(2);
}
const auth = 'Basic ' + Buffer.from(`${email}:${token}`).toString('base64');
const get = async (path) => {
  const res = await fetch(`https://${site}${path}`, { headers: { authorization: auth, accept: 'application/json' } });
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return res.json();
};
const results = [];
const check = (name, ok, detail) => { results.push(ok); console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ': ' + detail : ''}`); };

try {
  const prop = await get(`/rest/api/3/issue/${issueKey}/properties/actpath-classification`).catch(() => null);
  check('issue property actpath-classification', prop?.value?.riskLabel === expected, JSON.stringify(prop?.value ?? null).slice(0, 160));

  const issue = await get(`/rest/api/3/issue/${issueKey}?fields=labels,comment`);
  const labels = issue.fields.labels || [];
  const wantLabel = 'aiact-' + expected.toLowerCase().replace(/[^a-z]+/g, '-');
  check(`label ${wantLabel}`, labels.includes(wantLabel), labels.join(', '));

  const comments = issue.fields.comment?.comments || [];
  const text = JSON.stringify(comments.map((c) => c.body));
  check('ActPath comment with an Article citation', /Article \d+/.test(text) && /AI Act/i.test(text), `${comments.length} comments`);

  // Entity property aliases can take a minute to index after the first save.
  const jql = encodeURIComponent(`aiActRisk = "${expected}"`);
  const search = await get(`/rest/api/3/search/jql?jql=${jql}&fields=key&maxResults=100`);
  const keys = (search.issues || []).map((i) => i.key);
  check(`JQL aiActRisk = "${expected}" finds ${issueKey}`, keys.includes(issueKey), keys.join(', '));
} catch (err) {
  check('Jira REST calls', false, err.message);
}
const failed = results.filter((r) => !r).length;
console.log(failed ? `\n${failed} check(s) failed` : '\nAll Jira checks passed');
process.exit(failed ? 1 : 0);
