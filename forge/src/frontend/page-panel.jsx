// Confluence byline panel: classify the AI system the open page describes, right where it is designed.
import React from 'react';
import ForgeReconciler, { Heading, Inline, Stack, Text } from '@forge/react';
import { ClassificationView, useClassification } from './components/index.js';

export function PagePanel() {
  const state = useClassification('classifyPage');
  const title = state.response?.title;
  return (
    <Stack space="space.200">
      <Stack space="space.050">
        <Inline space="space.100" alignBlock="center">
          <Heading as="h1" size="medium">EU AI Act check</Heading>
        </Inline>
        {title ? <Text color="color.text.subtle">{`Page: ${title}`}</Text> : null}
      </Stack>
      <ClassificationView state={state} kind="page" />
    </Stack>
  );
}

ForgeReconciler.render(
  <React.StrictMode>
    <PagePanel />
  </React.StrictMode>,
);
