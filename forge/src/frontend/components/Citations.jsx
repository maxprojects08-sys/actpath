import React from 'react';
import { Heading, Link, List, ListItem, Stack, Text } from '@forge/react';
import { citationList } from './model';

/** Every legal source behind the result, linked to the official text where we can link it safely. */
/** @param {{ result: any, max?: number }} props */
export function Citations({ result, max = 12 }) {
  const items = citationList(result).slice(0, max);
  if (!items.length) return null;
  return (
    <Stack space="space.100">
      <Heading as="h3" size="xsmall">Legal sources</Heading>
      <List type="unordered">
        {items.map((item) => (
          <ListItem key={item.label}>
            {item.url ? <Link href={item.url} openNewTab>{item.label}</Link> : <Text>{item.label}</Text>}
          </ListItem>
        ))}
      </List>
      <Text size="small" color="color.text.subtle">Links open the official consolidated text of Regulation (EU) 2024/1689 on EUR-Lex.</Text>
    </Stack>
  );
}
