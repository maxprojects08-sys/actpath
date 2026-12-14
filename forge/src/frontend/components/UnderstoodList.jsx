import React from 'react';
import { Heading, Inline, List, ListItem, Stack, Tag, TagGroup, Text, Em } from '@forge/react';
import { annexUses, roleText } from './model';

/** What ActPath read from the text, each with the user's own words that led to it, so nothing looks like magic. */
export function UnderstoodList({ system }) {
  const understood = system?.understood ?? [];
  const uses = annexUses(system);
  return (
    <Stack space="space.100">
      <Heading as="h3" size="xsmall">What ActPath read from this</Heading>
      <Inline space="space.100" shouldWrap alignBlock="center">
        <Text><Em>Role:</Em> {roleText(system?.role)}</Text>
      </Inline>
      {uses.length ? (
        <TagGroup>
          {uses.map((u) => <Tag key={u.code} text={u.detail ? `${u.label}: ${u.detail}` : u.label} />)}
        </TagGroup>
      ) : <Text color="color.text.subtle">No Annex III use confirmed.</Text>}
      {understood.length ? (
        <List type="unordered">
          {understood.map((item) => (
            <ListItem key={`${item.fact}-${item.phrase}`}>
              <Text>{`${item.fact} `}<Em>{`(from “${item.phrase}”)`}</Em></Text>
            </ListItem>
          ))}
        </List>
      ) : null}
    </Stack>
  );
}
