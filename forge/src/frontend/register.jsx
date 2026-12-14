// AI Act register (Jira global page): every AI system the teams have checked, across Jira work items and
// Confluence design pages, most serious first, with the query to find them again.
import React, { useCallback, useEffect, useState } from 'react';
import ForgeReconciler, {
  Box, Button, Code, DynamicTable, EmptyState, Heading, Inline, Label, Link, Lozenge, SectionMessage, Stack, Text, Textfield, xcss,
} from '@forge/react';
import { invoke } from '@forge/bridge';
import {
  ErrorState, LoadingState, filterRegisterRows, formatDate, plural, productSearchUrl, registerSummary, riskRank, riskStyle, roleText, sortRegisterRows,
} from './components/index.js';

const tile = xcss({
  borderWidth: 'border.width',
  borderStyle: 'solid',
  borderColor: 'color.border',
  borderRadius: 'radius.medium',
  padding: 'space.150',
  minWidth: '140px',
});

const HEAD = (first) => ({
  cells: [
    { key: 'item', content: first, isSortable: true },
    { key: 'risk', content: 'Risk', isSortable: true },
    { key: 'role', content: 'Role', isSortable: true },
    { key: 'next', content: 'Next duties start', isSortable: true },
    { key: 'checked', content: 'Checked', isSortable: true },
  ],
});

function riskCell(label) {
  const style = riskStyle(label);
  return <Lozenge appearance={style.appearance} isBold>{style.short}</Lozenge>;
}

// In DynamicTable a cell's key is its sort value, so each key is what that column sorts by.
const pad = (n) => String(n).padStart(2, '0');
function rowsFor(items, kind) {
  return sortRegisterRows(items).map((item) => {
    const name = kind === 'issue' ? `${item.key} ${item.summary ?? ''}` : (item.title || `Page ${item.id}`);
    return {
      key: kind === 'issue' ? item.key : item.id,
      cells: [
        {
          key: name.toLowerCase(),
          content: kind === 'issue'
            ? <Link href={`/browse/${item.key}`}>{name}</Link>
            : (item.url ? <Link href={item.url}>{name}</Link> : <Text>{name}</Text>),
        },
        { key: `${pad(riskRank(item.riskLabel))} ${item.nextDeadline ?? '9999'}`, content: riskCell(item.riskLabel) },
        { key: item.role ?? 'zz', content: <Text>{item.role ? roleText(item.role) : 'Not confirmed'}</Text> },
        { key: item.nextDeadline ?? '9999-12-31', content: <Text>{formatDate(item.nextDeadline) ?? 'None upcoming'}</Text> },
        { key: item.classifiedOn ?? '0000-00-00', content: <Text>{formatDate(item.classifiedOn) ?? 'Unknown'}</Text> },
      ],
    };
  });
}

/** @param {{ title: string, source: any, kind: 'issue' | 'page', query: string | null, howTo: string, search?: string }} props */
function SourceSection({ title, source, kind, query, howTo, search = '' }) {
  if (!source) return null;
  if (!source.ok) {
    return (
      <SectionMessage appearance="warning" title={`${title}: not available`}>
        <Text>{source.error}</Text>
      </SectionMessage>
    );
  }
  const all = kind === 'issue' ? source.issues : source.pages;
  const items = filterRegisterRows(all, search);
  const searchUrl = productSearchUrl(kind, query);
  const noun = kind === 'issue' ? 'work items' : 'pages';
  return (
    <Stack space="space.100">
      <Inline space="space.100" alignBlock="center">
        <Heading as="h2" size="small">{title}</Heading>
        <Lozenge>{search.trim() ? `${items.length} of ${all?.length ?? 0}` : plural(items?.length ?? 0, kind === 'issue' ? 'work item' : 'page')}</Lozenge>
      </Inline>
      {items?.length ? (
        <DynamicTable caption={title} head={HEAD(kind === 'issue' ? 'Work item' : 'Page')} rows={rowsFor(items, kind)} rowsPerPage={10} />
      ) : all?.length ? (
        <Text color="color.text.subtle">{`No ${noun} match “${search.trim()}”.`}</Text>
      ) : (
        <EmptyState header={`No ${noun} checked yet`} description={howTo} width="wide" />
      )}
      {query ? (
        <Inline space="space.100" shouldWrap alignBlock="center">
          <Text size="small" color="color.text.subtle">{'Find them again with '}<Code>{query}</Code></Text>
          {searchUrl && all?.length ? (
            <Link href={searchUrl} openNewTab>{kind === 'issue' ? 'Open in Jira search (export to CSV there)' : 'Open in Confluence search'}</Link>
          ) : null}
        </Inline>
      ) : null}
    </Stack>
  );
}

export function Register() {
  const [risk, setRisk] = useState(/** @type {string | null} */ (null));
  const [data, setData] = useState(/** @type {any} */ (null));
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (riskLabel) => {
    setLoading(true);
    try {
      setData(await invoke('registerList', riskLabel ? { riskLabel } : {}));
    } catch {
      setData({ ok: false, error: 'The register did not load. Try again.' });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(null); }, [load]);

  return (
    <RegisterView
      risk={risk}
      data={data}
      loading={loading}
      onChoose={(label) => { setRisk(label); load(label); }}
      onRetry={() => load(risk)}
    />
  );
}

/**
 * The register's page for a given load state, without data fetching (used by the panel and by the design preview).
 * @param {{ risk: string | null, data: any, loading: boolean, onChoose: (label: string | null) => void, onRetry: () => void }} props
 */
export function RegisterView({ risk, data, loading, onChoose, onRetry }) {
  const choose = onChoose;
  const [search, setSearch] = useState('');
  const summary = data?.ok ? registerSummary(data.jira, data.confluence) : { total: 0, levels: [] };

  return (
    <Stack space="space.300">
      <Stack space="space.075">
        <Heading as="h1" size="large">AI Act register</Heading>
        <Text>Every AI system your teams have checked with ActPath, across Jira work items and Confluence design pages. Most serious first.</Text>
      </Stack>

      {data?.ok && !risk && summary.total > 0 ? (
        <Inline space="space.150" shouldWrap>
          {summary.levels.map((level) => (
            <Box key={level.label} xcss={tile}>
              <Stack space="space.075">
                <Lozenge appearance={level.appearance} isBold>{level.short}</Lozenge>
                <Heading as="h3" size="large">{String(level.count)}</Heading>
                <Text size="small" color="color.text.subtle">{level.meaning}</Text>
              </Stack>
            </Box>
          ))}
        </Inline>
      ) : null}

      <Inline space="space.075" shouldWrap alignBlock="center">
        <Text weight="medium">Show:</Text>
        <Button isSelected={!risk} onClick={() => choose(null)}>All</Button>
        {['PROHIBITED', 'HIGH-RISK', 'TRANSPARENCY', 'GPAI', 'NOT HIGH-RISK', 'MINIMAL'].map((label) => (
          <Button key={label} isSelected={risk === label} onClick={() => choose(label)}>{riskStyle(label).short}</Button>
        ))}
      </Inline>

      <Stack space="space.050">
        <Label labelFor="actpath-register-search">Search by name</Label>
        <Textfield
          id="actpath-register-search"
          name="search"
          placeholder="Work item key, summary or page title"
          value={search}
          onChange={(event) => setSearch(event?.target?.value ?? '')}
          width="medium"
        />
      </Stack>

      {loading ? <LoadingState label="Loading the register…" slowAfterMs={0} /> : null}
      {!loading && data && !data.ok ? <ErrorState message={data.error} onRetry={onRetry} /> : null}
      {!loading && data?.ok ? (
        <Stack space="space.400">
          <SourceSection
            title="Jira work items"
            kind="issue"
            source={data.jira}
            query={data.jira?.jql ?? null}
            howTo='Open a work item that describes an AI system, run "EU AI Act check" and choose "Save to work item".'
            search={search}
          />
          <SourceSection
            title="Confluence pages"
            kind="page"
            source={data.confluence}
            query={risk ? `actpathRisk = "${risk}"` : (data.confluence?.cql ?? null)}
            howTo='Open a design page, use "EU AI Act check" in the byline and choose "Save to page".'
            search={search}
          />
        </Stack>
      ) : null}

      <Text size="small" color="color.text.subtle">Legal information, not legal advice. Each result links to the exact articles on EUR-Lex.</Text>
    </Stack>
  );
}

ForgeReconciler.render(
  <React.StrictMode>
    <Register />
  </React.StrictMode>,
);
