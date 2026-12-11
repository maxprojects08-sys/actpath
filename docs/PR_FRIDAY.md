# Friday: React app on Vercel (Claude)

## Resum per al Max (català)

**Fet**
- App React (Next.js) en línia i pública, sense login: https://actpath-eu.vercel.app — vista de jutge: https://actpath-eu.vercel.app/?mode=judge
- API FastAPI en línia: https://actpath-api.vercel.app/api/health
- Landing amb comptadors reals (30/30, 808/808, 9/10), camí real del graf a la portada, assistent de 4 passos, veredicte amb "Verified path", viatge en el temps, deures per data, "When the law changes", what-if del CV (passa de Not high-risk a High-risk, +19/−2), graf d'evidències, calaix "Exact wording" amb el paràgraf oficial, mode "Under the hood" (consultes Cypher, SHA-256, capes, índexs, resultats, MCP), "Explore the whole Act" (cerca al text oficial i preguntes desades amb Cypher modern), checklist i PDF.
- API nova: `/api/act/search`, `/api/act/node`, `/api/duty/grounding`, `/api/law-change`, 5 preguntes desades amb Cypher modern, i `"cached": true` honest a les respostes de demo en memòria cau. Tests a `tests/test_friday_api.py`.
- `pyproject.toml` ara declara les dependències de l'API (Vercel les llegia d'allà i per això l'API de `main` fallava a Vercel).
- Documents: `submission/DEVPOST_FINAL.md`, `VIDEO_PLAN.md`, `LINKS.md`, `JUDGE_QA.md`, `GALLERY.md`, `FRIDAY_CHECKLIST.md`, captures `submission/screenshots/web-*.png`, README nou.

**No fet / limitacions**
- El codi ja és a GitHub, a la branca `claude/new-session-pdgz2k` (la sessió nova només pot pujar a aquesta branca).
- `actpath.vercel.app` és d'un altre compte, per això el domini és `actpath-eu.vercel.app`.
- Ja hi ha `submission/llm_baseline.md` (taula "AI alone vs ActPath", amb proves de McNemar exactes).

**Afegit després (divendres)**
- "What we understood": l'assistent llegeix la descripció i ressalta les teves frases; la intake reconeix 79 usos quotidians i més maneres de dir les coses.
- Números actuals: held-out 5/30 abans de preguntes (24 pregunten, 1 malament), 22/30 després; paritat nativa vs WASM 863/863; exemples cecs de la Comissió 36/41 (17/17 prohibits); `tests/test_readme_numbers.py` comprova els números publicats.
- El nou disseny fosc de la web està entrant ara.
- L'app a Vercel es desplega des de fitxers (no des de Git): després del merge no cal fer res perquè continuï funcionant.

**El que has de fer tu avui**: fer merge d'aquest PR, gravar el vídeo amb `VIDEO_PLAN.md`, omplir Devpost amb `DEVPOST_FINAL.md` i enviar abans de les 23:00.

## What exists after this branch

| Item | State |
|---|---|
| FastAPI endpoints health, demos, intake, screen (as_of), timeline, verify, what-if, explore, graph/stats, benchmark, checklist | From main, unchanged |
| Whole-Act text search, node reader, duty grounding, law change | New (`api/friday.py`) |
| Modern-Cypher saved questions (quantified paths, ANY SHORTEST, COUNT { }, EXISTS { }, text layer) | New |
| Honest cache provenance (`provenance.cached`) | New |
| React app (`web/`) | New |
| Vercel projects `actpath` and `actpath-api`, public | New |

## Deployment notes

Both Vercel projects build from a pinned commit of this public repository (no Git link, no token):

- `actpath-api`: `deploy/vercel-api/build.sh` downloads `codeload.github.com/.../tar.gz/<sha>` (with the 31 MB `.rl`) and assembles the API. To ship a new commit, change the SHA in `build.sh` (or set `ACTPATH_SHA`) and redeploy the bundle. The project's Ignored Build Step skips Git pushes without a root `build.sh`, so pushes to main cannot replace the working API.
- `actpath` (web): the project's build command downloads the same tarball, copies `web/` into place and runs `next build`; the SHA sits in the build command. A Git deployment was tried and failed: the project is not linked to the repo, so the Root Directory `web` was not honoured and the root `vercel.json` (Python API) took over.
- `actpath` rewrites `/api/*` to `https://actpath-api.vercel.app`, so the browser sees one domain.

## Visual critique log

**Round 1** (after v1 screenshots at 1440 and 390): (1) the hero overflowed horizontally on mobile because grid tracks took the max-content width of truncated lines; (2) the drawer overlay did not cover the page because the page transition transforms `<main>` and traps `position: fixed`; (3) the official wording rendered as one wall of text; (4) the evidence graph zoomed out until labels were unreadable; (5) no way to reach Explore on mobile. All fixed.

**Round 2**: (1) the hero background was a flat dot grid with no link to the subject; replaced by a quiet network with one gold path; (2) the landing jumped from numbers to cards without explaining how an answer is made; added a three-step sequence; (3) edge labels cluttered the graph; now only on the highlighted path and changed edges; (4) duty column cards overlapped; more row spacing; (5) wizard results titled with a truncated sentence; now "Your AI system" with the description below. Grammar fix for "1 deadline".

**Round 3**: the what-if list showed 19 added duties at once and pushed the diff graph off screen; now 6 with "Show 13 more".

**Round 4** (judge lens): judges land on `?mode=judge` at the landing page and saw nothing judge-specific above the fold; added "For judges: three places to look" with the live store panel; the Cypher panel sat at the bottom of a long result, so the verdict now links straight to it; Explore opened empty, now it opens on a live search; added an Open Graph image for link previews.

**Round 5**: the one-more-fact answers read "Provider"/"Deployer" (jargon), now plain words; the description disappeared after answering; the held-out evaluation was only a file path, now shown in judge mode from `/api/heldout`, honestly (3/30 exact verdicts without answering the follow-up question, 22/29 point sets).

**Round 6** (graphs, Friday morning): the what-if diff graph and the full evidence graph were clipped and unreadable (40 nodes in two columns at 30% zoom). Root cause of the clipping: this React Flow version reads `fitView` padding `0.12` as pixels, not a fraction. Now dense graphs switch to a top-to-bottom layout with the duties in a grid, Article nodes that only repeat a duty's citation are folded into the card (and the graph says so), the frame is sized to the cards, page scroll is no longer captured, and zoom buttons are added.

**Strict-judge review** (a separate reviewer read the diff): fixed hard-coded legal text in the wizard and result page (the "Why we ask" text now comes from the graph node each answer feeds), the law-change panel always using the Annex III schedule, string-sorted article lists, a redundant `EXISTS { }`, node types guessed from ids, a verify drawer that claimed success on failure, and a what-if that ignored time travel. The US-scope sentence now cites Article 2(1)(c).

**Round 7** (minimal, from user testing): the wizard asks at most three plain questions, one per screen, with two or three large choices; facts the description already settled are skipped. Listed uses show as short phrases from the graph's own summaries instead of Annex point codes, and the intake now lists every use the keyword rules pre-selected. The result keeps the verdict on top and puts duties, law change, what-if, graph and the judge panels in tabs; duty rows are one line and expand on click. The mobile result page went from 7,167 px to about 2,400 px tall, and judge panels no longer overflow at 390 px.

## Checks

`ruff`, `mypy`, `pytest`, `run_eval` (30/30, 808/808, 45/45), `validate_graph.py`, `web: tsc --noEmit`, `eslint`, `next build`: all green before each commit.
