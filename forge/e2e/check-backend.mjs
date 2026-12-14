#!/usr/bin/env node
// Checks every demo text against POST /api/forge/classify and compares with the expected result.
// Usage: node check-backend.mjs [baseUrl]   (default https://actpath-eu.vercel.app)
// Exit code 0 when every case matches, 1 otherwise. Node 18+ (global fetch), no dependencies.
import { readFile } from 'node:fs/promises';

const base = (process.argv[2] || 'https://actpath-eu.vercel.app').replace(/\/$/, '');
const cases = JSON.parse(await readFile(new URL('./cases.json', import.meta.url), 'utf8'));
let failed = 0;

for (const c of cases) {
  const started = Date.now();
  let body;
  try {
    const res = await fetch(`${base}/api/forge/classify`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ description: c.description, title: c.title, ...(c.answers ? { answers: c.answers } : {}) }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    body = await res.json();
  } catch (err) {
    failed++;
    console.log(`FAIL ${c.id}: request failed (${err.message})`);
    continue;
  }
  const ms = Date.now() - started;
  const e = c.expect;
  const got = {
    status: body.status,
    label: body.verdict?.label,
    role: body.system?.role,
    annex: (body.system?.annex_iii_points || []).map((p) => p.point_code),
    duties: (body.duties || []).length,
    question: body.question?.question,
  };
  const problems = [];
  if (e.status && got.status !== e.status) problems.push(`status ${got.status} != ${e.status}`);
  if (e.label && got.label !== e.label) problems.push(`label ${got.label} != ${e.label}`);
  if (e.role && got.role !== e.role) problems.push(`role ${got.role} != ${e.role}`);
  if (e.annex && !e.annex.every((p) => got.annex.includes(p))) problems.push(`annex ${got.annex} lacks ${e.annex}`);
  if (e.duties !== undefined && got.duties !== e.duties) problems.push(`duties ${got.duties} != ${e.duties}`);
  if (e.question && got.question !== e.question) problems.push(`question "${got.question}"`);
  if (ms > 20000) problems.push(`slow: ${ms} ms (Forge UI resolvers time out at 25 s)`);
  if (got.status === 'classified' && !body.verdict?.verified) problems.push('verdict not path-verified');
  if (problems.length) { failed++; console.log(`FAIL ${c.id} (${ms} ms): ${problems.join('; ')}`); }
  else console.log(`ok   ${c.id} (${ms} ms): ${got.status} ${got.label ?? ''} ${got.role ?? ''} ${got.annex.join(',')}`);
}
console.log(failed ? `\n${failed} of ${cases.length} cases failed` : `\nAll ${cases.length} cases match`);
process.exit(failed ? 1 : 0);
