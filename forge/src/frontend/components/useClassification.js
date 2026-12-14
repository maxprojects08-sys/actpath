import { useCallback, useEffect, useRef, useState } from 'react';
import { invoke as bridgeInvoke } from '@forge/bridge';
import { mergeAnswers, requestPayload, viewState } from './model.js';

/**
 * State machine shared by the Jira and Confluence panels.
 * `resolverKey` is the resolver function to call ('classifyPage' or 'classifyIssue'). Answers to ActPath's questions
 * accumulate here and are resent on every run, so the user answers each question once.
 */
export function useClassification(resolverKey, { autoRun = true, invoke = bridgeInvoke, warmUp = true } = {}) {
  const [answers, setAnswers] = useState({});
  const [response, setResponse] = useState(null);
  const [loading, setLoading] = useState(autoRun);
  const latest = useRef(0);

  const run = useCallback(async (nextAnswers) => {
    const ticket = ++latest.current;
    setLoading(true);
    try {
      const result = await invoke(resolverKey, requestPayload(nextAnswers));
      if (ticket === latest.current) setResponse(result);
    } catch (error) {
      if (ticket === latest.current) {
        setResponse({ ok: false, error: 'The check did not finish. Forge may have timed out while the ActPath API woke up. Try again.' });
      }
    } finally {
      if (ticket === latest.current) setLoading(false);
    }
  }, [invoke, resolverKey]);

  useEffect(() => {
    if (warmUp) invoke('warmUp').catch(() => {});
    if (autoRun) run({});
    // Run once when the panel opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const answer = useCallback((option) => {
    const next = mergeAnswers(answers, option);
    setAnswers(next);
    return run(next);
  }, [answers, run]);

  const retry = useCallback(() => run(answers), [answers, run]);

  const startOver = useCallback(() => {
    setAnswers({});
    return run({});
  }, [run]);

  const view = loading ? { kind: 'loading' } : viewState(response);
  return { view, response, answers, loading, run, answer, retry, startOver };
}
