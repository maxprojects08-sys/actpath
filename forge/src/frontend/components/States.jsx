import React, { useEffect, useState } from 'react';
import { Box, Button, EmptyState, Inline, SectionMessage, SectionMessageAction, Spinner, Stack, Text, xcss } from '@forge/react';

const bar = (width) => xcss({ backgroundColor: 'color.background.neutral', borderRadius: 'radius.small', height: '12px', width });
const placeholders = [bar('120px'), bar('80%'), bar('60%'), bar('70%')];

/**
 * Loading: a labelled spinner (announced to screen readers) plus placeholder bars, so the panel does not jump.
 * @param {{ label?: string, detail?: string, slowAfterMs?: number }} props
 */
export function LoadingState({ label = 'Checking against the EU AI Act…', detail, slowAfterMs = 6000 }) {
  // A first check can wake the serverless API; after a few seconds say so, so the wait does not look like a hang.
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!slowAfterMs) return undefined;
    const timer = setTimeout(() => setSlow(true), slowAfterMs);
    return () => clearTimeout(timer);
  }, [slowAfterMs]);
  return (
    <Stack space="space.200" testId="actpath-loading">
      <Inline space="space.100" alignBlock="center">
        <Spinner size="medium" label={label} />
        <Text>{label}</Text>
      </Inline>
      {detail ? <Text color="color.text.subtle">{detail}</Text> : null}
      {slow ? <Text color="color.text.subtle">Still working. The ActPath service may be starting up, which can take up to 20 seconds the first time.</Text> : null}
      <Stack space="space.100">
        {placeholders.map((style, index) => <Box key={index} xcss={style} />)}
      </Stack>
    </Stack>
  );
}

/** Errors say what happened and what to do next, with a retry when retrying can help. */
/** @param {{ message: string, onRetry?: () => any, retryable?: boolean, title?: string }} props */
export function ErrorState({ message, onRetry, retryable = true, title = 'ActPath could not check this' }) {
  const actions = retryable && onRetry ? [<SectionMessageAction key="retry" onClick={onRetry}>Try again</SectionMessageAction>] : undefined;
  return (
    <SectionMessage appearance="error" title={title} actions={actions} testId="actpath-error">
      <Text>{message}</Text>
    </SectionMessage>
  );
}

/** Nothing to read: guide the user to the fix instead of showing an error. */
/** @param {{ kind?: string, onRetry?: () => any }} props */
export function EmptyPageState({ kind = 'page', onRetry }) {
  const thing = kind === 'issue' ? 'work item' : 'page';
  return (
    <EmptyState
      header={`This ${thing} has nothing to check yet`}
      description={`Describe the AI system in the ${thing}: what it does, who uses it and on whom. Then check again.`}
      primaryAction={onRetry ? <Button appearance="primary" onClick={onRetry}>Check again</Button> : undefined}
      testId="actpath-empty"
    />
  );
}

/** Classified, but no verdict: say so plainly and point to what would help. */
/** @param {{ onRetry?: () => any }} props */
export function NoVerdictState({ onRetry }) {
  return (
    <SectionMessage appearance="information" title="No AI Act verdict for this text" testId="actpath-no-verdict">
      <Stack space="space.100">
        <Text>ActPath did not find an AI system it can classify. If this describes one, add what it does, who uses it and on whom.</Text>
        {onRetry ? <Box><Button onClick={onRetry}>Check again</Button></Box> : null}
      </Stack>
    </SectionMessage>
  );
}
