// Renders each panel state with the real components to preview/out/*.html (npm run preview).
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { ClassificationView } from '../src/frontend/components';
import { Heading, Stack, Text } from '@forge/react';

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
console.log(Object.keys(states).join(' '));
