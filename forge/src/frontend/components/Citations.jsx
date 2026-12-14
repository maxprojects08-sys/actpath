import React from 'react';
import { Heading, Inline, Link, Stack, Text } from '@forge/react';
import { citationGroups } from './model.js';

/**
 * Every legal source behind the verdict and the duties, one link per article or annex, so the list stays short.
 * @param {{ result: any }} props
 */
export function Citations({ result }) {
  const { linked, other } = citationGroups(result);
  if (!linked.length && !other.length) return null;
  return (
    <Stack space="space.100">
      <Heading as="h3" size="xsmall">Legal sources</Heading>
      {linked.length ? (
        <Inline space="space.150" rowSpace="space.050" shouldWrap>
          {linked.map((item) => <Link key={item.label} href={item.url} openNewTab>{item.text}</Link>)}
        </Inline>
      ) : null}
      {other.length ? <Text size="small" color="color.text.subtle">{`Also cited: ${other.join('; ')}`}</Text> : null}
      <Text size="small" color="color.text.subtle">Links open the official consolidated text of Regulation (EU) 2024/1689 on EUR-Lex.</Text>
    </Stack>
  );
}
