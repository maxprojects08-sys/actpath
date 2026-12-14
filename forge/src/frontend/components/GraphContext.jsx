import React, { useEffect, useState } from 'react';
import { invoke as bridgeInvoke } from '@forge/bridge';
import { Button, Inline, Lozenge, SectionMessage, Stack, Text } from '@forge/react';
import { RiskLozenge } from './RiskBadge.jsx';

/** Plain-language status of one Teamwork Graph source. Empty also covers a scope an admin has not granted. */
const SOURCE_STATUS = {
  ok: { text: 'used', appearance: 'success' },
  empty: { text: 'nothing found', appearance: 'default' },
  error: { text: 'not available', appearance: 'removed' },
};

const PUBLISH_REASONS = {
  not_connected: 'An admin has not connected the ActPath findings connector yet (Atlassian Administration, Connected apps, ActPath, Connections).',
};

/**
 * Teamwork Graph strip for the Jira issue panel: what context ActPath read around this work item, and a button to
 * publish the finding into Teamwork Graph (or withdraw it). Every action re-reads and re-classifies on the server;
 * the resolvers take the work item from the panel context, never from this component.
 * @param {{ answers?: any, canPublish?: boolean, invoke?: (key: string, payload?: any) => Promise<any> }} props
 */
export function GraphContext({ answers, canPublish = true, invoke = bridgeInvoke }) {
  const [context, setContext] = useState(/** @type {any} */ ({ status: 'loading' }));
  const [check, setCheck] = useState(/** @type {any} */ ({ status: 'idle' }));
  const [publish, setPublish] = useState(/** @type {{ kind: string, message?: string, objectId?: string }} */ ({ kind: 'idle' }));

  useEffect(() => {
    let live = true;
    invoke('graphContext')
      .then((reply) => { if (live) setContext(reply ?? { status: 'error', error: 'No answer from Teamwork Graph.' }); })
      .catch(() => { if (live) setContext({ status: 'error', error: 'Teamwork Graph could not be read.' }); });
    return () => { live = false; };
  }, [invoke]);

  const run = async (key, payload) => {
    setPublish({ kind: key === 'publishFinding' ? 'publishing' : 'withdrawing' });
    try {
      const reply = await invoke(key, payload);
      if (reply?.status !== 'ok') {
        setPublish({ kind: 'error', message: reply?.error ?? (reply?.status === 'needs_input' ? 'Answer the open question first.' : 'That did not finish. Try again.') });
        return;
      }
      if (key === 'withdrawFinding') {
        setPublish(reply.withdrawn ? { kind: 'withdrawn' } : { kind: 'error', message: reply.errors?.[0] ?? 'Nothing was withdrawn: the connector is not connected.' });
        return;
      }
      const p = reply.publication ?? {};
      if (p.published) setPublish({ kind: 'published', objectId: p.objectId });
      else setPublish({ kind: 'error', message: PUBLISH_REASONS[p.reason] ?? `Teamwork Graph did not accept the finding: ${p.reason ?? 'unknown reason'}.` });
    } catch {
      setPublish({ kind: 'error', message: 'That did not finish. Try again.' });
    }
  };

  const checkWithContext = async () => {
    setCheck({ status: 'checking' });
    try {
      const reply = await invoke('classifyWithGraph', answers ? { answers } : {});
      setCheck(reply ?? { status: 'error', error: 'No answer.' });
    } catch {
      setCheck({ status: 'error', error: 'That did not finish. Try again.' });
    }
  };

  const busy = publish.kind === 'publishing' || publish.kind === 'withdrawing';
  const sources = Array.isArray(context.sources) ? context.sources : [];

  return (
    <Stack space="space.100" testId="actpath-graph-context">
      <Text weight="medium">Teamwork Graph</Text>
      {context.status === 'loading' ? <Text color="color.text.subtle">Reading linked work, comments, goals and pages…</Text> : null}
      {context.status === 'ok' ? <Text>{context.summary}</Text> : null}
      {context.status === 'error' ? <Text color="color.text.subtle">{`Context not read: ${context.error ?? 'Teamwork Graph is not available.'} The check uses the work item's own text.`}</Text> : null}
      {sources.length ? (
        <Inline space="space.075" shouldWrap>
          {sources.map((s) => (
            <Lozenge key={s.id} appearance={(SOURCE_STATUS[s.status] ?? SOURCE_STATUS.error).appearance}>
              {`${s.label}: ${(SOURCE_STATUS[s.status] ?? SOURCE_STATUS.error).text}`}
            </Lozenge>
          ))}
        </Inline>
      ) : null}
      {context.status === 'ok' && Array.isArray(context.used) && context.used.length ? (
        <Stack space="space.075">
          {check.status === 'ok' ? (
            <Inline space="space.100" alignBlock="center" shouldWrap testId="actpath-graph-verdict">
              <Text>With this context:</Text>
              <RiskLozenge label={check.label} />
              <Text>{`${check.plainLabel ?? check.label}${typeof check.dutyCount === 'number' ? `, ${check.dutyCount} duties` : ''}.`}</Text>
            </Inline>
          ) : null}
          {check.status === 'needs_input' ? <Text>{`Even with this context, ActPath needs an answer: ${check.question ?? 'answer the open question above.'}`}</Text> : null}
          {check.status === 'error' ? <Text color="color.text.danger">{check.error ?? 'That did not finish. Try again.'}</Text> : null}
          {check.status === 'ok' ? null : (
            <Button isDisabled={check.status === 'checking'} onClick={checkWithContext}>
              {check.status === 'checking' ? 'Checking…' : 'Check again with this context'}
            </Button>
          )}
        </Stack>
      ) : null}
      {canPublish ? (
        <Stack space="space.075">
          {publish.kind === 'published' ? (
            <SectionMessage appearance="success" title="Published to Teamwork Graph" testId="actpath-graph-published">
              <Text>The finding is linked to this work item and can be found in Atlassian search and Rovo. It holds the verdict, duties and articles, not the work item's text.</Text>
            </SectionMessage>
          ) : null}
          {publish.kind === 'withdrawn' ? <Text>The finding was removed from Teamwork Graph.</Text> : null}
          <Inline space="space.100">
            <Button isDisabled={busy} onClick={() => run('publishFinding', answers ? { answers } : {})}>
              {publish.kind === 'publishing' ? 'Publishing…' : publish.kind === 'published' ? 'Publish again' : 'Publish to Teamwork Graph'}
            </Button>
            {publish.kind === 'published' || publish.kind === 'withdrawing' ? (
              <Button appearance="subtle" isDisabled={busy} onClick={() => run('withdrawFinding')}>
                {publish.kind === 'withdrawing' ? 'Withdrawing…' : 'Withdraw'}
              </Button>
            ) : null}
          </Inline>
          {publish.kind === 'error' ? <Text color="color.text.danger">{publish.message}</Text> : null}
        </Stack>
      ) : null}
    </Stack>
  );
}
