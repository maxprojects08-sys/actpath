import React from 'react';
import { Box, Button, Heading, Inline, Stack, Text, xcss } from '@forge/react';

const cardStyle = xcss({
  backgroundColor: 'color.background.information',
  borderRadius: 'radius.medium',
  padding: 'space.200',
});

/**
 * The one decisive question ActPath could not answer from the text. Each option is a real button (keyboard and
 * screen-reader friendly); choosing one resends its facts as answers. Nothing is guessed on the user's behalf.
 */
/** @param {{ question: any, onAnswer?: (option: any) => any, isBusy?: boolean }} props */
export function QuestionCard({ question, onAnswer, isBusy = false }) {
  if (!question) return null;
  return (
    <Box xcss={cardStyle}>
      <Stack space="space.150">
        <Heading as="h3" size="xsmall">One question before the verdict</Heading>
        <Text>{question.question}</Text>
        <Inline space="space.100" shouldWrap>
          {(question.options ?? []).map((option, index) => (
            <Button
              key={option.value}
              appearance={index === 0 ? 'primary' : 'default'}
              isDisabled={isBusy}
              onClick={() => onAnswer?.(option)}
            >
              {option.label}
            </Button>
          ))}
        </Inline>
        <Text size="small" color="color.text.subtle">The answer decides which part of the EU AI Act applies, so ActPath asks instead of guessing.</Text>
      </Stack>
    </Box>
  );
}
