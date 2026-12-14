import React, { useState } from 'react';
import { invoke as bridgeInvoke } from '@forge/bridge';
import { Button, Code, SectionMessage, SectionMessageAction, Stack, Text } from '@forge/react';
import { requestPayload, riskStyle } from './model.js';

/**
 * "Save to page" / "Save to work item": writes the result back where the team works, then says exactly what was
 * written and how to find it again. The resolver re-runs the check server-side before saving.
 * @param {{ resolverKey: string, answers: any, target?: 'page' | 'issue', invoke?: (key: string, payload: any) => Promise<any>, onSaved?: (r: any) => any }} props
 */
export function SaveResult({ resolverKey, answers, target = 'page', invoke = bridgeInvoke, onSaved }) {
  const [status, setStatus] = useState(/** @type {{ kind: string, saved?: any, message?: string, retryable?: boolean }} */ ({ kind: 'idle' }));
  const thing = target === 'issue' ? 'work item' : 'page';

  const save = async () => {
    setStatus({ kind: 'saving' });
    try {
      const response = await invoke(resolverKey, requestPayload(answers));
      if (response?.ok) {
        setStatus({ kind: 'saved', saved: response.saved });
        onSaved?.(response);
      } else setStatus({ kind: 'error', message: response?.error ?? 'The result was not saved.', retryable: response?.retryable !== false });
    } catch {
      setStatus({ kind: 'error', message: 'Forge did not finish saving. Nothing was changed on this ' + thing + '.', retryable: true });
    }
  };

  if (status.kind === 'saved') {
    const saved = status.saved ?? {};
    const risk = saved.property?.riskLabel;
    const query = saved.cql ?? (risk ? `aiActRisk = "${risk}"` : null);
    return (
      <SectionMessage appearance="success" title={`Saved on this ${thing}`} testId="actpath-saved">
        <Stack space="space.075">
          <Text>{`${risk ? `${riskStyle(risk).short} result saved` : 'Result saved'}${saved.label ? ` with the label ${saved.label}` : ''}${target === 'issue' && saved.commentId ? ', and a comment lists the duties and articles' : ''}.`}</Text>
          {query ? <Text>{`Find every ${thing} like this one with `}<Code>{query}</Code></Text> : null}
        </Stack>
      </SectionMessage>
    );
  }
  if (status.kind === 'error') {
    const actions = status.retryable ? [<SectionMessageAction key="retry" onClick={save}>Try saving again</SectionMessageAction>] : undefined;
    return (
      <SectionMessage appearance="error" title={`Not saved on this ${thing}`} actions={actions} testId="actpath-save-error">
        <Text>{status.message}</Text>
      </SectionMessage>
    );
  }
  return (
    <Button appearance="primary" isDisabled={status.kind === 'saving'} onClick={save}>
      {status.kind === 'saving' ? 'Saving…' : `Save to ${thing}`}
    </Button>
  );
}
