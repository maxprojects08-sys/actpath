# ActPath design notes

The direction is "the citation is the interface". ActPath should read like an excellent official
reference tool: quiet, exact, dense where it must be. One thing is allowed to be memorable: the
legal path, drawn as a gold thread through its citations. Everything else steps back.

Tokens live in `app/globals.css`. Token names are a contract; values may change.


## Current direction: the demo-video look (overrides the sections below where they conflict)

The app now matches the five 1920x1080 reference images for the demo video (brief in the coordinator's
refs/BRIEF.md). Near-black page (#05070d) with a blurred spectrum light floor fixed along the bottom
(gold, orange, pink, violet, teal). Bricolage Grotesque for headings and big numbers (-0.04em), IBM
Plex Sans for body, IBM Plex Mono for small uppercase labels (`.label`, 55% white). All three are
self-hosted through next/font in app/layout.tsx (latin subset, swap, metric fallbacks).

Gold #f5b915 is the accent and the "on" state. Red #ff2b3d is only for High-risk and Prohibited;
teal #19c3b0 only for Not high-risk, In force, Verified (and the calm "likely minimal risk" note).
Token names did not change, only values: `ink*` is now light text, `paper` the page, `card` the
flat fallback of glass.

Utilities in `@layer components` (so Tailwind utilities override them): `.glass` dark glass card,
`.pill` chip with a gold on state (`aria-pressed`, `aria-checked`, `aria-current`, `.pill-on`),
`.seg` segmented container, `.spectrum` animated conic border (`--spectrum-w`) and `.spectrum-glow`,
`.orb` glossy orb with `.orb-gold` / `.orb-red` / `.orb-teal`, `.label`, `.display`, `.cite` (mono).

Header: the ActPath wordmark (Bricolage Grotesque Bold, gold-gradient "A", white "ctPath"; the "A" alone below 420px; `app/icon.svg` is the same "A" as a path), Screen / What-if / Explore pill nav (What-if opens the result's What-if tab
via `?tab=whatif` and the `actpath:tab` event), graph stats from /api/graph/stats, the "Under the
hood" switch. Home: mono label, "Is my AI legal?" with "legal?" in gold, the spectrum ask pill with
a round gold send button, "I built it" / "I use it" (passed to the wizard, which then does not ask
the role), demo chips from /api/demos. Wizard: glass "What we understood" card, the person's phrases
highlighted in gold, the topic row first in gold, glass answer rows with a spectrum border and gold
orb on the chosen one. Motion: cubic-bezier(0.22, 1, 0.36, 1), 300 to 600 ms, 8 px rise with a 60 ms
stagger on the home, off under prefers-reduced-motion.

## Type

| Role | Face | Where |
| --- | --- | --- |
| Law and questions | **Source Serif 4** (variable, optical size axis) | `.display`, `font-display`, `font-serif`, `.cite` |
| Interface | **Schibsted Grotesk** (variable) | body default, `font-sans` |
| Code | **Atkinson Hyperlegible Mono** (variable) | `font-mono`, `.cypher` |

Why this pair:

- **Source Serif 4** is a transitional serif in the Fournier tradition, the family of the faces
  that set official journals and statute books. It has a real optical-size axis: at 48 px it uses
  the sharp display cut, at 15 px the sturdy text cut, from one file. That makes it carry both the
  big question on the home page and a small citation in a duty row, without looking like a
  newspaper. It reads as "the law speaking".
- **Citations are always set in the serif** (`.cite`). In most grotesques "Annex III", "Il" and
  "1" are near-identical vertical bars; in a legal tool "Article 6(1)(l)" must be unambiguous. The
  serif's I, l and 1 are all different shapes.
- **Schibsted Grotesk** is the interface voice: a sturdy, slightly narrow grotesque made for a
  Scandinavian news publisher's product UI. It is plain without being the default SaaS sans, it is
  compact enough for dense duty lists, and its weight axis lets labels sit at 500 and headings in
  the UI at 600 with no extra files. Clearly different from the serif, so the two never blur.
- **Atkinson Hyperlegible Mono** (Braille Institute) is used only for Cypher and identifiers. It
  disambiguates 0/O and 1/l/I, which matters when a judge reads a query. It is never used for
  small labels or metadata.

Not used, on purpose: Inter, Space Grotesk, Bricolage Grotesque, Instrument Serif, Fraunces,
Playfair, DM Sans, Poppins, Manrope, IBM Plex (the previous system).

### Scale

A modular scale of about 1.25 from a 16 px base. Use these sizes; do not invent in-between ones.

| Step | Size / line height | Face | Use |
| --- | --- | --- | --- |
| Display | 56–64 / 1.02, weight 600 | serif | Home question only |
| H1 | 36–44 / 1.08, weight 600 | serif | Wizard question, verdict word, page titles |
| H2 | 26–28 / 1.15, weight 600 | serif | Section titles |
| H3 | 20 / 1.3, weight 600 | serif | Sub-sections, the verdict's legal basis |
| Lead | 18–19 / 1.5 | sans | One sentence under a heading |
| Body | 16 / 1.55 | sans | Default |
| Small | 14 / 1.45 | sans | Secondary text, footers |
| Micro | 12.5–13 / 1.4 | sans | Counts, timestamps. Sentence case, never tracked caps |

Line length: body copy at most `max-w-[62ch]`; serif text at most `max-w-[68ch]`.
Headings use `text-wrap: balance` (set globally for h1–h3).

## Colour

Three jobs, never mixed:

- **Ink** (`ink` #14234b): a deep navy from the EU's reflex blue. All reading text and every
  primary button. `ink-2` #3f4a68 for secondary text, `ink-3` #5f6985 for tertiary (AA 4.6:1 on
  `line-2`, 5.0:1 on `paper`).
- **Gold** (`gold` #e0a100): **the path**. The thread of a legal path, its nodes, and the
  "you are here" rule under the active nav item or tab. Gold is a stroke or a fill, never text (it
  is 2.3:1 on white). Text that must be gold uses `gold-ink` #6b4a00 on `gold-soft`.
  Gold never carries meaning alone: a label or position always says the same thing.
- **Risk** (`risk-*`): only for verdicts and duty status. Every risk colour is at least 5.5:1 on
  white and on its own `-soft` tint.
  - `risk-banned` #9c1a33 prohibited
  - `risk-high` #a3420c high-risk
  - `risk-info` #5a3c9c transparency and GPAI (purple, so it never reads as the ink blue)
  - `risk-ok` #11674f minimal / not high-risk

Surfaces: `paper` #f4f6f9 (page), `card` #ffffff (raised surfaces), `line` #d6dce6 (rules,
borders), `line-2` #e8ecf2 (quiet fills, inner rules). `code` #0e1733 for code blocks.

No gradients, no glows, no blurred shapes. Shadows only for things that float over content
(drawers, popovers): one shadow, `0 24px 60px -24px rgb(20 35 75 / 0.35)`.

## Structure: rules before boxes

- Separate content with whitespace first, a 1 px `line` rule second, a box last.
- A box (white `card` with a `line` ring) is for something you act on or that floats: the ask box,
  answer options, drawers, code. Lists of duties, examples, stats are **ruled lists**, not cards.
- No eyebrow labels above headings, no tracked all-caps, no middle-dot meta strings (use commas or
  separate lines), no numbered markers unless it is a real sequence (the wizard steps are).

## Radius hierarchy

Defined as tokens, so Tailwind gives `rounded-sheet`, `rounded-panel`, `rounded-control`,
`rounded-tag`:

| Token | px | Use |
| --- | --- | --- |
| `sheet` | 18 | The one writing surface (ask box) and the verdict sheet |
| `panel` | 12 | Panels, drawers, code blocks |
| `control` | 8 | Buttons, inputs, answer options, segmented tabs |
| `tag` | 4 | Status tags, citations, `Pill` |

`rounded-full` is only for things that are genuinely round: path nodes, the switch.

## Components (`components/ui.tsx`)

- `Button`: `primary` is ink on white text, `secondary` is white with a line ring, `ghost` is text.
  8 px radius, min height 40 px. No arrows in button text, and no icon unless the icon is the
  whole meaning (copy, close).
- `Tabs`: `bar` is a ruled section menu with a sliding gold rule; `pill` is a segmented control.
  `icon` is still accepted on items but is no longer drawn.
- `Pill`: a 4 px tag. Use it for status, not decoration.
- `ErrorNote`: a soft red block with a left rule; says what happened and offers "Try again".

## Motion

- Motion answers a person's action: choosing an option, expanding, switching tabs, moving between
  wizard questions. Durations 150–250 ms, `ease-out-path`.
- One orchestrated moment in the whole app: **the verdict's path draws itself** on the result.
  Nothing else animates on load. No fade-and-slide-up entrances, no hover lifts, no counters.
- Page changes cross-fade (180 ms), no slide.
- `prefers-reduced-motion` turns everything into an instant change (global rule in globals.css,
  plus `useReducedMotion` in framer-motion code).

## The path signature

The logo is an "A" drawn as a route: a node, a climb, a turn along the crossbar, a gold node.
The same grammar is used wherever a legal path appears:

- a **node** is a 10–12 px circle: ink outline when it is a step, ink fill when it is passed,
  gold fill when it is the destination (the duty, the verdict, the end of the wizard);
- a **thread** is a 2 px line (3 px when it is the main path), ink-3 at 40 % for context,
  gold for the path that answers the question;
- the **labels** on a path are citations, set with `.cite` (serif), the plain-language name under
  them in the sans.

Where it appears: the gold rule under the ask box's writing lines (it grows as you write), the
wizard progress (three nodes on a thread: a real sequence), and the verdict path on the result page.

**The home page has no graph imagery at all**: no network backdrop, no example node diagram, no
dotted grids or meshes. The owner was explicit. Paths are drawn only where they carry an answer.

## Layout: the editorial two-column grid

Pages that ask something use one asymmetric grid on wide screens (`lg:grid-cols-12`, gap-x 48 px):

```
| col 1-5: the question, set large in the serif | col 6-12: the place to answer it      |
| Is your AI legal in the EU?                   | [ruled writing sheet]                  |
|-----------------------------------------------|----------------------------------------|  <- 1 px ink rule
| What the answer can be (H2)                   | ruled list: verdict word | example     |
```

- Left column: headings and a short lead (max 34–40ch). Right column: inputs, options, ruled lists.
- Sections are separated by a full-width rule (`border-t`; `border-ink` for the first major
  break under the fold, `border-line` for the rest), then the next section's H2 in the left column.
- On phones everything stacks in reading order: heading, lead, then the content.
- The wizard uses the same grid: question on the left (with the person's own description quoted
  under it, gold left rule), answer rows on the right.
- Answer options: two to four are big bordered rows (8 px radius, 60 px min height, a radio drawn
  as a path node that fills ink with a gold centre). Five or more become a ruled list (rules between
  rows, no boxes), like a table of contents.
- Judge-only sections on the home page (`JudgeIntro` included) should sit on the same grid: H2 in
  the left five columns, content in the right seven, a `border-line` rule above.
- The ask box is a ruled sheet: 44 px ruled lines, the description in the serif at 24 px, like
  filling in an official form. Its note line says which day the Act is applied as of.

## The wizard reads the description back

After Check, the left column shows "What we understood": the person's own sentence with each phrase
the intake matched underlined in gold and numbered like a footnote, and under it a ruled list of the
plain facts those phrases settled (role, listed use with its Annex III reference, chatbot, content
generation, possible Article 5 practice...). Facts from the text are not asked again; each has a
"Change" link that asks it. One detected use becomes a confirmation ("We read this as recruitment.
Is that right?") with the answer pre-selected. The count says how many questions are left and that
the description covered the rest. Phrases come from `suggested_facts.fact_reasons`; fact labels are
short UI labels, use names come from the graph. The wizard passes `understood` on `Subject` for the
result page.

When the intake names an everyday topic (`suggested_facts.topics`, e.g. "Email spam filtering"),
the list leads with "You're talking about email spam filtering (\"spam\")" and its phrase is underlined; up to three topics are listed, most specific first. If nothing
the Act looks at was found (no Article 5 practice, Annex III use, Annex I product, Article 50 or
general-purpose AI signal), a short note with a green rule says it is likely minimal risk unless the
questions change that, and the area question comes with "None of these" first and pre-selected, so
it is one tap. The topic travels on `Subject.understood` with `kind: "topic"`. Without topics the
wizard behaves as before.

Area and use are one question. When the text named no use, the wizard asks for the area; if that
area lists several uses, they open right under it, on the same screen, ranked by how close each is
to the description, and the closest is marked "Closest to what you wrote" when it is clearly ahead.
The longest path is now two screens (area with its use, then role), and the role screen disappears
when "I built it" or "I use it" was picked on the home page.

## Copy

Plain, specific, sentence case, active voice. One verb per action, everywhere: "Check" sends a
description (home and wizard), "Change" reopens one fact, "Edit the description" goes back to the
text, "Next" and "See result" move through the questions, "Cancel" leaves. Small counts are words
("two questions"); the progress label keeps digits ("Question 1 of 2"). Contractions are used the
same way in a set of answers ("Yes, that's it" / "No, it's something else"). Buttons say what happens: "Check", "Next",
"See result". No "Unlock", "Seamless", "Supercharge", "Effortless". No emojis. "Legal
information, not legal advice." stays visible in the footer. No legal wording in the frontend:
titles, citations and summaries come from the API.
