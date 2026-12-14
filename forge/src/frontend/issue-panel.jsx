import React, { useEffect, useState } from 'react';
import ForgeReconciler, {
  Box, Button, Heading, Inline, Link, List, ListItem, LoadingButton, Lozenge, SectionMessage, Spinner, Stack, Text, xcss,
} from '@forge/react';
import { invoke } from '@forge/bridge';

const APPEARANCE = {
  PROHIBITED: 'removed', 'HIGH-RISK': 'moved', TRANSPARENCY: 'inprogress', GPAI: 'new', 'NOT HIGH-RISK': 'success', MINIMAL: 'success',
};

const card = xcss({ padding: 'space.150', borderRadius: 'border.radius', backgroundColor: 'color.background.neutral.subtle', borderColor: 'color.border', borderWidth: 'border.width', borderStyle: 'solid' });

function groupByDate(duties) {
  const groups = new Map();
  for (const duty of duties) {
    const key = duty.in_force ? 'In force now' : duty.applies_from ? `From ${duty.applies_from}` : 'Date not set';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(duty);
  }
  return [...groups.entries()];
}

function Verdict({ result }) {
  const v = result.verdict;
  if (!v) return null;
  const points = (result.system?.annex_iii_points ?? []).map((p) => `Annex III ${p.point_code}`).join(', ');
  return (
    <Stack space="space.100">
      <Inline space="space.100" alignBlock="center">
        <Lozenge appearance={APPEARANCE[v.label] ?? 'default'} isBold>{v.label}</Lozenge>
        {result.system?.role && <Lozenge>{result.system.role}</Lozenge>}
        {points && <Text size="small">{points}</Text>}
      </Inline>
      <Text weight="bold">{v.plain_label}</Text>
      <Text>{v.why}</Text>
    </Stack>
  );
}

function Duties({ result }) {
  const duties = result.duties ?? [];
  if (!duties.length) return <Text>No duties under the AI Act were found for this use and role.</Text>;
  return (
    <Stack space="space.150">
      {result.next_deadline && (
        <Text>
          <Text as="strong">Next deadline: {result.next_deadline.date}</Text> ({result.next_deadline.days} days, {result.next_deadline.duty_count} duties start)
        </Text>
      )}
      {groupByDate(duties).map(([heading, items]) => (
        <Stack key={heading} space="space.050">
          <Heading size="xsmall">{heading}</Heading>
          <List type="unordered">
            {items.map((d) => (
              <ListItem key={d.id}>
                <Text>
                  {d.title} · {d.eurlex_url ? <Link href={d.eurlex_url} openNewTab>{d.article}</Link> : d.article}
                </Text>
              </ListItem>
            ))}
          </List>
        </Stack>
      ))}
      {result.duty_count > duties.length && <Text size="small">and {result.duty_count - duties.length} more duties in the full report.</Text>}
    </Stack>
  );
}

function Question({ result, onAnswer, busy }) {
  const q = result.question;
  return (
    <SectionMessage appearance="information" title="One question before the verdict">
      <Stack space="space.100">
        <Text>{q.question}</Text>
        <Inline space="space.100" shouldWrap>
          {q.options.map((o) => (
            <Button key={o.value} isDisabled={busy} onClick={() => onAnswer(o.facts)}>{o.label}</Button>
          ))}
        </Inline>
      </Stack>
    </SectionMessage>
  );
}

function Understood({ result }) {
  const items = result.system?.understood ?? [];
  if (!items.length) return null;
  return (
    <Text size="small">
      Read from this work item: {items.map((u) => `${u.fact} ("${u.phrase}")`).join('; ')}
    </Text>
  );
}

function Provenance({ result }) {
  const p = result.provenance;
  return (
    <Text size="small" color="color.text.subtlest">
      {p ? `${p.verified_claims}/${p.total_claims} claims re-checked against the legal graph ${p.graph_version}. ` : ''}
      {result.disclaimer}
    </Text>
  );
}

function SavedSummary({ saved }) {
  return (
    <Box xcss={card}>
      <Stack space="space.050">
        <Inline space="space.100" alignBlock="center">
          <Text weight="bold">Saved result</Text>
          <Lozenge appearance={APPEARANCE[saved.riskLabel] ?? 'default'}>{saved.riskLabel ?? 'Unknown'}</Lozenge>
        </Inline>
        <Text size="small">
          {saved.role ? `Role ${saved.role}. ` : ''}{saved.nextDeadline ? `Next deadline ${saved.nextDeadline}. ` : ''}Checked on {saved.classifiedOn}.
        </Text>
      </Stack>
    </Box>
  );
}

function App() {
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(null);
  const [answers, setAnswers] = useState({});
  const [response, setResponse] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    invoke('warmUp').catch(() => {});
    invoke('issueState')
      .then((state) => { if (state.ok) setSaved(state.saved); else setError(state.error); })
      .catch(() => setError('Could not read this work item.'))
      .finally(() => setLoading(false));
  }, []);

  const run = async (next = answers) => {
    setBusy(true); setError(null); setNotice(null);
    try {
      const reply = await invoke('classifyIssue', { answers: next });
      if (reply.ok) { setResponse(reply); setAnswers(next); } else setError(reply.error);
    } catch {
      setError('The check did not finish. Try again in a moment.');
    } finally { setBusy(false); }
  };

  const save = async () => {
    setSaving(true); setError(null);
    try {
      const reply = await invoke('saveIssue', { answers });
      if (reply.ok) {
        setSaved(reply.saved.property);
        setResponse((r) => ({ ...r, result: reply.result }));
        setNotice(`Saved. Label ${reply.saved.label}, comment added. Find similar work items with JQL: aiActRisk = "${reply.result.verdict?.label}"`);
      } else setError(reply.error);
    } catch {
      setError('Saving did not finish. Try again in a moment.');
    } finally { setSaving(false); }
  };

  if (loading) return <Spinner label="Loading" />;
  const result = response?.result;

  return (
    <Stack space="space.200">
      {error && <SectionMessage appearance="error"><Text>{error}</Text></SectionMessage>}
      {notice && <SectionMessage appearance="success"><Text>{notice}</Text></SectionMessage>}
      {saved && !result && <SavedSummary saved={saved} />}
      {!result && (
        <Stack space="space.100">
          <Text>Check the AI system described in this work item against the EU AI Act: risk level, the duties for your role, their dates and the exact articles.</Text>
          <Inline>
            <LoadingButton appearance="primary" isLoading={busy} onClick={() => run({})}>
              {saved ? 'Check again' : 'Check against the EU AI Act'}
            </LoadingButton>
          </Inline>
        </Stack>
      )}
      {result?.status === 'needs_input' && (
        <Stack space="space.150">
          <Understood result={result} />
          <Question result={result} busy={busy} onAnswer={(facts) => run({ ...answers, ...facts })} />
        </Stack>
      )}
      {result?.status === 'classified' && (
        <Stack space="space.200">
          <Verdict result={result} />
          <Understood result={result} />
          <Duties result={result} />
          <Inline space="space.100">
            <LoadingButton appearance="primary" isLoading={saving} onClick={save}>Save to work item</LoadingButton>
            <Button appearance="subtle" isDisabled={busy} onClick={() => run({})}>Check again</Button>
            <Link href={result.web_app_url} openNewTab>Full report</Link>
          </Inline>
          <Provenance result={result} />
        </Stack>
      )}
    </Stack>
  );
}

ForgeReconciler.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
