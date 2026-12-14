import React from 'react';
import { Box, Button, Inline, Stack, Text, xcss } from '@forge/react';
import { RiskBadge } from './RiskBadge.jsx';
import { DutyList } from './DutyList.jsx';
import { Citations } from './Citations.jsx';
import { UnderstoodList } from './UnderstoodList.jsx';
import { QuestionCard } from './QuestionCard.jsx';
import { ProvenanceFooter } from './ProvenanceFooter.jsx';
import { EmptyPageState, ErrorState, LoadingState, NoVerdictState } from './States.jsx';
import { answeredSummary, deadlineSentence } from './model.js';

const deadlineStyle = xcss({
  backgroundColor: 'color.background.warning',
  borderRadius: 'radius.medium',
  padding: 'space.100',
});

const divider = xcss({
  borderTopWidth: 'border.width',
  borderTopStyle: 'solid',
  borderTopColor: 'color.border',
  paddingTop: 'space.150',
});

/** The answers the user gave, with a way to undo them. */
/** @param {{ answers: any, onStartOver?: () => any, isBusy?: boolean }} props */
function AnsweredBar({ answers, onStartOver, isBusy }) {
  const lines = answeredSummary(answers);
  if (!lines.length) return null;
  return (
    <Inline space="space.100" alignBlock="center" shouldWrap>
      <Text size="small" color="color.text.subtle">{`You told us: ${lines.join(' · ')}`}</Text>
      <Button appearance="subtle" spacing="compact" isDisabled={isBusy} onClick={onStartOver}>Change answers</Button>
    </Inline>
  );
}

/**
 * A classified result: verdict, next date, duties by date, sources, what was read, and provenance.
 * @param {{ result: any, answers?: any, onStartOver?: () => any, onRecheck?: () => any, extraActions?: any, isBusy?: boolean }} props
 */
export function ClassifiedResult({ result, answers, onStartOver, onRecheck, extraActions, isBusy }) {
  const deadline = deadlineSentence(result.next_deadline);
  return (
    <Stack space="space.250">
      <RiskBadge verdict={result.verdict} />
      {deadline ? (
        <Box xcss={deadlineStyle}>
          <Text>{`Next date: ${deadline}`}</Text>
        </Box>
      ) : null}
      <AnsweredBar answers={answers} onStartOver={onStartOver} isBusy={isBusy} />
      <Inline space="space.100" shouldWrap>
        {extraActions}
        {onRecheck ? <Button appearance="subtle" iconBefore="refresh" isDisabled={isBusy} onClick={onRecheck}>Check again</Button> : null}
      </Inline>
      <DutyList duties={result.duties} dutyCount={result.duty_count} webAppUrl={result.web_app_url} />
      <Citations result={result} />
      <Box xcss={divider}>
        <UnderstoodList system={result.system} collapsible />
      </Box>
      <Box xcss={divider}>
        <ProvenanceFooter provenance={result.provenance} disclaimer={result.disclaimer} webAppUrl={result.web_app_url} />
      </Box>
    </Stack>
  );
}

/**
 * Renders whichever state the classification is in. Both panels use this, so Jira and Confluence look identical.
 * `kind` is 'page' or 'issue' and only changes wording.
 * @param {{ state: any, kind?: 'page' | 'issue', extraActions?: any, loadingDetail?: string }} props
 */
export function ClassificationView({ state, kind = 'page', extraActions, loadingDetail }) {
  const { view, answers, answer, retry, startOver, loading } = state;
  switch (view.kind) {
    case 'idle':
    case 'loading':
      return <LoadingState detail={loadingDetail ?? `Reading this ${kind === 'issue' ? 'work item' : 'page'} and checking it against the legal graph. The first check can take a few seconds.`} />;
    case 'empty':
      return <EmptyPageState kind={kind} onRetry={retry} />;
    case 'error':
      return <ErrorState title={view.title} message={view.message} retryable={view.retryable} onRetry={retry} />;
    case 'question':
      return (
        <Stack space="space.250">
          <QuestionCard question={view.result.question} onAnswer={answer} isBusy={loading} />
          <AnsweredBar answers={answers} onStartOver={startOver} isBusy={loading} />
          <UnderstoodList system={view.result.system} />
          <ProvenanceFooter disclaimer={view.result.disclaimer} webAppUrl={view.result.web_app_url} />
        </Stack>
      );
    case 'no-verdict':
      return <NoVerdictState onRetry={retry} />;
    case 'result':
      return (
        <ClassifiedResult
          result={view.result}
          answers={answers}
          onStartOver={startOver}
          onRecheck={retry}
          extraActions={extraActions}
          isBusy={loading}
        />
      );
    default:
      return <ErrorState message="Unexpected state." onRetry={retry} />;
  }
}
