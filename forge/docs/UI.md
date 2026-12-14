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

## Error messages

Every failure names what broke and what to do. The UI resolvers return `{ ok: false, error, code, retryable }`
(the Rovo/MCP actions keep `{ status: 'error', error }`). The panel picks its title from `code` and only shows
"Try again" when retrying can help.

| Code | When | Title | Retry |
| --- | --- | --- | --- |
| `api_not_found` | ActPath API answers 404 (e.g. while redeploying) | The ActPath service is unavailable | yes |
| `api_server` | ActPath API 5xx or 429 | The ActPath service had a problem | yes |
| `api_timeout` | No answer within 12 s (one automatic retry first) | The ActPath service is taking too long | yes |
| `api_network` | Forge cannot connect (egress, DNS) | Forge could not reach the ActPath service | yes |
| `api_auth` | ActPath API 401/403 | The ActPath service refused the request | no |
| `api_rejected` | Other ActPath 4xx, with the API's own message | The ActPath service could not use this text | no |
| `not_found` / `forbidden` | Jira or Confluence 404 / 401/403 | Not found, or no permission / You do not have permission | no |
| `forge_timeout` | `invoke()` rejected: Forge stopped the function at 25 s | The check took too long | yes |
| `forge_auth` | `invoke()` rejected: the user has not granted access | Access needs your approval | yes |
| `forge_error` | Any other rejected `invoke()` | The panel could not run the check | yes |

An empty page or work item is not an error: it shows the empty state that explains what to write.

## Themes and dark mode

UI Kit renders with Atlassian design tokens, and the panels use only tokens (`color.text.subtle`,
`color.background.information`, `radius.medium`, `space.*`) and UI Kit appearances. There are no hex colours, so
the panels follow the user's light, dark or high-contrast theme in Jira and Confluence with no extra code. Risk is
always a text label in the lozenge, never colour alone, and green is only used for minimal / not high-risk.

## Accessibility checklist (audited 14 Dec 2026)

- One `h1` per panel, `h2`/`h3` below it; every action is a real button or link (keyboard reachable, with visible focus from ADS).
- Errors are `SectionMessage`s (announced) with a title that names the failure and, only when it can help, a retry action.
- Loading has a labelled spinner, and after 6 s a line explaining that the service may be starting.
- The register search field has a visible label tied to it with `labelFor`/`id`; tables have captions and sortable headers.
- External links (EUR-Lex, product search) open in a new tab and say where they go.

## Performance

- One classify call per distinct question: results are cached for 6 hours in app storage under a SHA-256 of the
  request (no page text is stored). Saving after a check reuses it; "Check again" bypasses it (`fresh: true`).
- `warmUp` pings `/api/health` while the panel loads, so a cold serverless start overlaps with reading the page.
- Timeouts: 12 s first try plus one 10 s retry for timeouts, network errors and 5xx, inside Forge's 25 s resolver limit.
