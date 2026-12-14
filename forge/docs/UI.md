# ActPath panels: UI notes

The Jira issue panel and the Confluence page panel share one set of UI Kit components in
`src/frontend/components/`, so a verdict looks and reads the same in both products.

## States

Every panel is in exactly one state, decided by `viewState()` in `components/model.js`:

| State | When | What the user sees |
| --- | --- | --- |
| loading | the check is running | labelled spinner and placeholder bars, so the layout does not jump |
| question | a decisive fact is missing | one question, each answer a button; the answer is resent with every later check |
| result | a verdict was reached | risk badge, next date, duties grouped by date, legal sources, what was read, provenance |
| no-verdict | classified, but no AI system found | a short explanation and "Check again" |
| empty | the page or work item has no text | guidance on what to write, not an error |
| error | the API or Forge failed | what happened, and "Try again" when retrying can help |

## Citations

- Each duty shows its exact article as a link to the official consolidated text on EUR-Lex, opening in a new tab.
- "Legal sources" lists every article behind the verdict and the duties, deduplicated.
- Only articles and annexes of Regulation (EU) 2024/1689 are linked. Citations of other acts (for example the
  Digital Omnibus, Regulation (EU) 2026/1744) are shown as text, so a link never points at the wrong law.

## Accessibility

- The risk level is always written as text in the badge; colour is never the only signal. Each label has a
  plain-language sentence saying what it means.
- Headings set an explicit level (`h1` panel title, `h2` verdict, `h3` sections, `h4` date groups) for
  screen-reader navigation; tests fail if a heading has no level.
- Answers are real buttons, so they work with a keyboard and are announced by screen readers.
- The loading spinner carries a label, which screen readers announce.
- Dates use one fixed format ("2 Dec 2027") and relative time ("in 353 days").

## Checks

- `npm test` runs the model unit tests and renders the real panel code against API answers recorded from
  `/api/forge/classify` (`test/fixtures/`), with UI Kit swapped for host elements.
- `npm run check:ui` type-checks every component against `@forge/react`'s own prop types, so an invalid
  prop or a component UI Kit does not export fails before deploy.

## Preview without a site

`npm run preview` renders every panel state with the real components to `preview/out/*.html`, using an
HTML stand-in for UI Kit styled like the Atlassian Design System. It is for design review before a deploy is
possible; it approximates UI Kit and is not a substitute for screenshots from a real site.

## Writing results back

- **Save to work item / Save to page** sits right under the verdict. The resolver re-runs the check on the
  server before saving, so what is stored is what the legal graph says now. The confirmation says exactly what
  was written (risk level, `aiact-*` label) and the query to find it again.
- In Confluence the saved verdict also shows in the page byline ("AI Act: High-risk") on every view, and the
  content property `actpath_classification` is indexed for CQL: `actpathRisk = "HIGH-RISK"`.

## AI Act register (Jira global page)

One list of every AI system the teams have checked, across Jira work items and Confluence pages: totals per
risk level, a filter, tables sorted most serious first and then by the nearest date, and the JQL/CQL behind
each list. If one product is not available, its section shows a warning and the other still loads.
