// Jira issue panel: classify the AI system the work item describes and save the result on it.
import React, { useEffect, useState } from 'react';
import ForgeReconciler, { Heading, Inline, LoadingButton, SectionMessage, Stack, Text } from '@forge/react';
import { invoke } from '@forge/bridge';
import { ClassificationView, RiskLozenge, useClassification } from './components/index.js';

/** @param {{ saved: any }} props */
function SavedLine({ saved }) {
  if (!saved?.riskLabel) return null;
  const parts = [saved.role ? `Role ${saved.role}` : null, saved.nextDeadline ? `next deadline ${saved.nextDeadline}` : null,
    saved.classifiedOn ? `saved ${saved.classifiedOn}` : null].filter(Boolean);
  return (
    <Inline space="space.100" alignBlock="center">
      <Text color="color.text.subtle">Saved result:</Text>
      <RiskLozenge label={saved.riskLabel} />
      <Text color="color.text.subtle">{parts.join(' · ')}</Text>
    </Inline>
  );
}

export function IssuePanel() {
  const state = useClassification('classifyIssue');
  const [saved, setSaved] = useState(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    invoke('issueState')
      .then((/** @type {any} */ reply) => { if (reply?.ok) setSaved(reply.saved); })
      .catch(() => {});
  }, []);

  const save = async () => {
    setSaving(true);
    setNotice(null);
    try {
      /** @type {any} */
      const reply = await invoke('saveIssue', { answers: state.answers });
      if (reply?.ok) {
        setSaved(reply.saved.property);
        setNotice({
          appearance: 'success',
          text: `Saved. Label ${reply.saved.label} and a comment were added. Find similar work items with JQL: aiActRisk = "${reply.result?.verdict?.label}"`,
        });
      } else {
        setNotice({ appearance: 'error', text: reply?.error ?? 'Saving did not finish. Try again in a moment.' });
      }
    } catch {
      setNotice({ appearance: 'error', text: 'Saving did not finish. Try again in a moment.' });
    } finally {
      setSaving(false);
    }
  };

  const canSave = state.view.kind === 'result';
  return (
    <Stack space="space.200">
      <Stack space="space.050">
        <Heading as="h1" size="medium">EU AI Act check</Heading>
        <SavedLine saved={saved} />
      </Stack>
      {notice ? (
        <SectionMessage appearance={notice.appearance}>
          <Text>{notice.text}</Text>
        </SectionMessage>
      ) : null}
      <ClassificationView
        state={state}
        kind="issue"
        extraActions={canSave ? (
          <LoadingButton appearance="primary" isLoading={saving} onClick={save}>Save to work item</LoadingButton>
        ) : null}
      />
    </Stack>
  );
}

ForgeReconciler.render(
  <React.StrictMode>
    <IssuePanel />
  </React.StrictMode>,
);
