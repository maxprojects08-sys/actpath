// Confluence byline panel: classify the AI system the open page describes, right where it is designed,
// and save the verdict on the page (byline, label and a CQL-searchable property).
import React, { useEffect, useState } from 'react';
import ForgeReconciler, { Heading, Lozenge, Inline, Stack, Text } from '@forge/react';
import { invoke } from '@forge/bridge';
import { ClassificationView, SaveResult, formatDate, riskStyle, useClassification } from './components/index.js';

export function PagePanel() {
  const state = useClassification('classifyPage');
  const [saved, setSaved] = useState(/** @type {any} */ (null));

  useEffect(() => {
    invoke('pageState').then((/** @type {any} */ r) => { if (r?.ok && r.saved) setSaved(r.saved); }).catch(() => {});
  }, []);

  const title = state.response?.title;
  const save = (
    <SaveResult
      key={JSON.stringify(state.answers)}
      resolverKey="savePage"
      answers={state.answers}
      target="page"
      onSaved={(r) => setSaved(r.saved?.property ?? null)}
    />
  );
  return (
    <Stack space="space.200">
      <Stack space="space.050">
        <Heading as="h1" size="medium">EU AI Act check</Heading>
        {title ? <Text color="color.text.subtle">{`Page: ${title}`}</Text> : null}
        {saved?.riskLabel ? (
          <Inline space="space.075" alignBlock="center" shouldWrap>
            <Text size="small" color="color.text.subtle">Saved on this page:</Text>
            <Lozenge appearance={riskStyle(saved.riskLabel).appearance}>{riskStyle(saved.riskLabel).short}</Lozenge>
            {saved.classifiedOn ? <Text size="small" color="color.text.subtle">{`on ${formatDate(saved.classifiedOn) ?? saved.classifiedOn}`}</Text> : null}
          </Inline>
        ) : null}
      </Stack>
      <ClassificationView state={state} kind="page" extraActions={save} />
    </Stack>
  );
}

ForgeReconciler.render(
  <React.StrictMode>
    <PagePanel />
  </React.StrictMode>,
);
