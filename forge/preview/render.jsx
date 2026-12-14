// Renders each panel state with the real components to preview/out/*.html (npm run preview).
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { ClassificationView } from '../src/frontend/components';
import { Heading, Stack, Text } from '@forge/react';
import { RegisterView } from '../src/frontend/register.jsx';

const fixture = (n) => JSON.parse(readFileSync(`${process.cwd()}/test/fixtures/${n}.json`));
const noop = () => {};
const state = (view, answers = {}) => ({ view, answers, answer: noop, retry: noop, startOver: noop, loading: false });
const states = {
  'high-risk': state({ kind: 'result', result: fixture('classified-high-risk') }, { role: 'deployer' }),
  question: state({ kind: 'question', result: fixture('needs-input-role') }),
  transparency: state({ kind: 'result', result: fixture('classified-chatbot') }),
  minimal: state({ kind: 'result', result: fixture('classified-minimal') }),
  loading: state({ kind: 'loading' }),
  empty: state({ kind: 'empty' }),
  error: state({ kind: 'error', message: 'The ActPath API did not answer in time. Try again in a moment.', retryable: true }),
};
const out = `${process.cwd()}/preview/out/`;
mkdirSync(out, { recursive: true });
for (const [name, s] of Object.entries(states)) {
  const body = renderToStaticMarkup(
    <Stack space="space.200">
      <Stack space="space.050">
        <Heading as="h1" size="medium">EU AI Act check</Heading>
        <Text color="color.text.subtle">Page: CV ranking for recruiters</Text>
      </Stack>
      <ClassificationView state={s} kind="page" />
    </Stack>,
  );
  writeFileSync(`${out}${name}.html`, `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${name}</title><style>body{margin:0;font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:#F8F8F8}main{width:520px;margin:24px;background:#fff;border-radius:8px;box-shadow:0 8px 12px #1E1F2126,0 0 1px #1E1F214f;padding:20px}</style></head><body><main>${body}</main></body></html>`);
}

// The Jira "AI Act register" global page, filled with the five Confluence demo pages and three work items.
const registerData = {
  ok: true,
  jira: { ok: true, jql: 'aiActRisk IS NOT EMPTY ORDER BY aiActNextDeadline ASC, updated DESC', counts: { 'HIGH-RISK': 1, TRANSPARENCY: 1, MINIMAL: 1 }, issues: [
    { key: 'HR-12', summary: 'Rank incoming CVs for recruiters', riskLabel: 'HIGH-RISK', role: 'deployer', nextDeadline: '2027-12-02', classifiedOn: '2026-12-14' },
    { key: 'CS-40', summary: 'Customer support chatbot on the help centre', riskLabel: 'TRANSPARENCY', role: 'provider', nextDeadline: null, classifiedOn: '2026-12-14' },
    { key: 'OPS-7', summary: 'Spam filter for the shared inbox', riskLabel: 'MINIMAL', role: 'deployer', nextDeadline: null, classifiedOn: '2026-12-13' },
  ] },
  confluence: { ok: true, cql: 'actpathRisk IS NOT NULL', counts: { PROHIBITED: 1, 'HIGH-RISK': 2, TRANSPARENCY: 1, MINIMAL: 1 }, pages: [
    { id: '4128769', title: 'Agent wellbeing monitor', url: '#', riskLabel: 'PROHIBITED', role: 'deployer', nextDeadline: null, classifiedOn: '2026-12-14' },
    { id: '4063233', title: 'Candidate ranking service', url: '#', riskLabel: 'HIGH-RISK', role: 'deployer', nextDeadline: '2027-12-02', classifiedOn: '2026-12-14' },
    { id: '4161537', title: 'Loan pre-approval scoring', url: '#', riskLabel: 'HIGH-RISK', role: 'provider', nextDeadline: '2027-12-02', classifiedOn: '2026-12-14' },
    { id: '4096001', title: 'Customer support assistant', url: '#', riskLabel: 'TRANSPARENCY', role: 'provider', nextDeadline: null, classifiedOn: '2026-12-14' },
    { id: '4030487', title: 'Meeting notes summariser', url: '#', riskLabel: 'MINIMAL', role: 'deployer', nextDeadline: null, classifiedOn: '2026-12-14' },
  ] },
};
const registerBody = renderToStaticMarkup(<RegisterView risk={null} data={registerData} loading={false} onChoose={noop} onRetry={noop} />);
writeFileSync(`${out}register.html`, `<!DOCTYPE html><html><head><meta charset="utf-8"><title>register</title><style>body{margin:0;font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:#fff}main{width:1040px;margin:32px 40px}</style></head><body><main>${registerBody}</main></body></html>`);
console.log([...Object.keys(states), 'register'].join(' '));
