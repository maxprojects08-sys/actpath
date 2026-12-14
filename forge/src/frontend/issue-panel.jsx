// Jira issue panel: classify the AI system the work item describes and save the result on it
// (searchable issue property, aiact-* label and a comment with the duties and articles).
import React, { useEffect, useState } from 'react';
import ForgeReconciler, { Heading, Inline, Stack, Text } from '@forge/react';
import { invoke } from '@forge/bridge';
import { ClassificationView, GraphContext, RiskLozenge, SaveResult, formatDate, roleText, useClassification } from './components/index.js';

/** @param {{ saved: any }} props */
function SavedLine({ saved }) {
  if (!saved?.riskLabel) return null;
  const parts = [
    saved.role ? roleText(saved.role) : null,
    saved.nextDeadline ? `next duties start ${formatDate(saved.nextDeadline) ?? saved.nextDeadline}` : null,
    saved.classifiedOn ? `saved ${formatDate(saved.classifiedOn) ?? saved.classifiedOn}` : null,
  ].filter(Boolean);
  return (
    <Inline space="space.075" alignBlock="center" shouldWrap>
      <Text size="small" color="color.text.subtle">Saved on this work item:</Text>
      <RiskLozenge label={saved.riskLabel} />
      {parts.length ? <Text size="small" color="color.text.subtle">{parts.join(' · ')}</Text> : null}
    </Inline>
  );
}

export function IssuePanel() {
  const state = useClassification('classifyIssue');
  const [saved, setSaved] = useState(/** @type {any} */ (null));

  useEffect(() => {
    invoke('issueState')
      .then((/** @type {any} */ reply) => { if (reply?.ok && reply.saved) setSaved(reply.saved); })
      .catch(() => {});
  }, []);

  const save = (
    <SaveResult
      key={JSON.stringify(state.answers)}
      resolverKey="saveIssue"
      answers={state.answers}
      target="issue"
      onSaved={(reply) => setSaved(reply.saved?.property ?? null)}
    />
  );
  return (
    <Stack space="space.200">
      <Stack space="space.050">
        <Heading as="h1" size="medium">EU AI Act check</Heading>
        <SavedLine saved={saved} />
      </Stack>
      <ClassificationView state={state} kind="issue" extraActions={save} />
      {state.view.kind === 'result' || state.view.kind === 'question' ? (
        <GraphContext answers={state.answers} canPublish={state.view.kind === 'result'} />
      ) : null}
    </Stack>
  );
}

ForgeReconciler.render(
  <React.StrictMode>
    <IssuePanel />
  </React.StrictMode>,
);
