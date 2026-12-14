import React from 'react';
import { Heading, Inline, Lozenge, Stack, Text } from '@forge/react';
import { riskStyle } from './model.js';

/** Verdict header: a bold lozenge with the label as text (never colour alone), the plain label and what it means. */
/** @param {{ verdict: any, headingLevel?: 'h2' | 'h3' | 'h4' }} props */
export function RiskBadge({ verdict, headingLevel = 'h2' }) {
  const style = riskStyle(verdict?.label);
  return (
    <Stack space="space.075">
      <Inline space="space.100" alignBlock="center" shouldWrap>
        <Lozenge appearance={style.appearance} isBold testId="actpath-risk-badge">
          {style.short}
        </Lozenge>
        {verdict?.verified ? <Lozenge appearance="success">Graph-checked</Lozenge> : null}
      </Inline>
      {verdict?.plain_label ? <Heading as={headingLevel} size="small">{verdict.plain_label}</Heading> : null}
      <Text>{style.meaning}</Text>
      {verdict?.why ? <Text color="color.text.subtle">{verdict.why}</Text> : null}
    </Stack>
  );
}

/** Small inline version for list rows and bylines. */
export function RiskLozenge({ label }) {
  const style = riskStyle(label);
  return <Lozenge appearance={style.appearance} isBold>{style.short}</Lozenge>;
}
