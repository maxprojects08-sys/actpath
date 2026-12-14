import React from 'react';
import { Inline, Link, Stack, Text } from '@forge/react';
import { provenanceSentence } from './model.js';

const DEFAULT_DISCLAIMER = 'Legal information, not legal advice. Check the cited articles before relying on this result.';

/** Where the answer came from, and the line every ActPath screen ends with. */
/** @param {{ provenance?: any, disclaimer?: string, webAppUrl?: string, dataNotice?: boolean }} props */
export function ProvenanceFooter({ provenance, disclaimer, webAppUrl, dataNotice = true }) {
  const sentence = provenanceSentence(provenance);
  return (
    <Stack space="space.050">
      {sentence ? <Text size="small" color="color.text.subtle">{sentence}</Text> : null}
      <Text size="small" color="color.text.subtle">{disclaimer || DEFAULT_DISCLAIMER}</Text>
      {dataNotice ? (
        <Text size="small" color="color.text.subtle">
          The text is sent to the ActPath API to be classified and is not stored there.
        </Text>
      ) : null}
      {webAppUrl ? (
        <Inline>
          <Link href={webAppUrl} openNewTab>Open ActPath for the full evidence graph</Link>
        </Inline>
      ) : null}
    </Stack>
  );
}
