# ActPath handoff (Friday 11 Dec 2026, about 07:40 Barcelona)

Use this to continue in a new session that has push access to `maxprojects08-sys/actpath`.
Section A is the original brief, kept whole. Section B is the current state. Section C is how to continue.

This is a snapshot from Friday morning. Numbers and features have changed since; the README and `submission/DEVPOST_FINAL.md` have the current ones (for example, the held-out score before questions is now 7/30, and `submission/llm_baseline.md` now exists).

---

## A. Original brief (unchanged)

You are working alone, unattended, in the cloud, for Max (first-year computer engineering student in Barcelona) on ActPath, his entry in the "Relate by Neo4j Hackathon" on Devpost (370+ entries, 3 prizes). His only goal is to WIN 1st prize. Deadline: Friday 11 Dec 2026 18:00 PST = Saturday 12 Dec 03:00 Barcelona. Write code, docs and UI copy in English; write every message and summary for Max in Catalan, short and plain, no emojis. Work at full speed for as long as you can; never stop because you think you are done (see ENDLESS BACKLOG).

### Decisions Max took on Thursday (do not reopen)
- The final product is a React (Next.js) web app on Vercel calling the Python engine through a FastAPI API on Vercel. Streamlit is NOT the fallback and gets no work; leave it untouched.
- Max explicitly asked to create the Vercel projects, deploy them, and make the production app public (no login) so judges can open it. Vercel team: Skyrank, teamId `team_WRi756QkxjpV54cAwrkLJpR5`. The Vercel GitHub integration already sees the repo `maxprojects08-sys/actpath`. A smoke test proved relate-db 1.5.0 runs in a Vercel Python function (project actpath-vercel-test, repo maxprojects08-sys/actpath-vercel-test: copy data/ai_act.rl to /tmp and open read-only; vercel.json "functions": {"api/index.py": {"includeFiles": "data/**", "maxDuration": 30}} + rewrite /api/(.*) -> /api/index; framework preset "Other").
- Two experiences in one app: a SIMPLE mode for normal users (default; plain language, no backend talk) and a JUDGE / "Under the hood" mode (a clear toggle in the header, also reachable with `?mode=judge`) that reveals the Cypher behind each step, the evidence graph, query timings, Relate capabilities used, the eval numbers and the MCP agent. The Devpost "Try it out" link will point to `?mode=judge`.
- Visual bar: as polished as Max's other project Skyrank (Vercel project "skyrank" in the same team). Assume the first version looks mediocre; improve it in repeated screenshot-critique rounds.
- No community-vote posts: there is no public-vote prize.

### Repo and safety
- Repo github.com/maxprojects08-sys/actpath (public). Work ONLY on branch `claude-friday` from the latest origin/main. NEVER push to main (Codex may push to main from Max's laptop). Push after every finished item; open ONE pull request "Friday: React app on Vercel (Claude)" early and keep its description current. Merge origin/main into the branch every 60-90 minutes.
- Never change legal conclusions silently; keep eval 30/30 and parity 45/45 identical; every legal node keeps its exact citation. After each item run: `python -m ruff check actpath scripts tests`; `python -m mypy --ignore-missing-imports actpath`; `python -m pytest -q`; `python -m scripts.run_eval`; `python scripts/validate_graph.py`; plus the frontend lint/typecheck/build. Commit only when green. Read AGENTS.md first.
- The shell cannot reach *.vercel.app; check deployments with the Vercel tools (get_deployment, list_deployment_events for build logs, web_fetch_vercel_url). Take screenshots on localhost (npm run build && npm start, and the API with uvicorn) with Playwright.

### Legal and positioning facts
- Annex III high-risk rules apply from 2 Dec 2027, Annex I from 2 Aug 2028 (Digital Omnibus, Regulation (EU) 2026/1744); new Art 5(1)(ba)/(bb) prohibitions from 2 Dec 2026. Do NOT move Arts 43/47/48/49/72/73/86 duties to 2026-08-02. Bitemporal versioning is ActPath's own modelling pattern. The 512-dim vector is a deterministic feature-hash vector; retrieval only suggests Annex III points and never decides risk.
- What-if climax: a "CV formatting tool" (reformats/anonymises CVs, no scoring, a human reads every CV) is NOT high-risk under Art 6(3); toggling "It profiles people" flips it to HIGH-RISK. Never present candidate ranking as escaping high-risk.
- The AI Act applies to any company whose AI is used in the EU, including US companies: say so on the landing page and in Devpost.
- ActPath answers the "Legal Citation Graphs" idea in github.com/jexp/relate-ideas (Michael Hunger): whether a duty applies to you on a date is computed per query, as a path. Honest positioning: a frontier LLM alone gets most verdicts right; ActPath's value is that every answer is a checkable, reproducible, offline, time-aware graph path. Never claim "LLMs get it wrong". Every legal node is hand-checked against its citation (say "hand-checked graph"; do not chase node count).
- Judges (Neo4j Relate team: Hunger, Lyon, Hane, Kollegger, Lin, Smith, Reif, Chin) score: Relate & connected context 30, Functionality 25, Usefulness 20, Documentation & reproducibility 15, Creativity 10. Closest rivals: Crosswalk (NIST controls graph, every claim re-checked against a graph path, what-if, zero-install WASM explorer, 19/20 vs 9/20 baseline) and InFocus (law in force on a date, MCP agent demo). Match or beat them visibly.

### Status at Thursday 23:15 (from the brief)
- Two reviews ranked ActPath 4th (86/100) behind ISNAD 88, Crosswalk 88, Groundwork 86. Codex then fixed most gaps on main: CI green with README badge; "every conclusion comes from Cypher"; intake codes resolved in the graph; the whole official AI Act text imported as a text layer (1,838 nodes, 4,199 relationships, sources in data/sources/, scripts/import_act_text.py; the .rl is about 31 MB); Article 111(2) transition; API examples from live handlers; vercel.json with includeFiles "{data,submission}/**"; /api/screen performance fix (about 0.7 s cold, ms warm).
- Do not touch held-out/baseline numbers unless the files exist. If submission/llm_baseline.md exists, show an honest "LLM alone vs ActPath" table.
- VIDEO: Max records it himself on Friday morning. Top priority was a working, good-looking PUBLIC React app early, then keep improving all day. A short submission/VIDEO_PLAN.md (1:50) is enough.

### Steps from the brief
- STEP 0 review Codex's work and fix bugs. STEP 1 API live on Vercel ("actpath-api"). STEP 2 React app v1 (landing with real counters from /api/benchmark, 4-step wizard, result with verdict, duties timeline, Omnibus box, Verified badge calling /api/verify, time-travel slider, what-if, React Flow evidence graph, judge mode with per-step Cypher, matching provenance, Relate capabilities, Explore with saved questions, measured results with reproduce commands, MCP section, checklist download and print, accessibility, responsive 1440 and 390, no legal text hard-coded in the frontend). STEP 3 visual elevation loop (at least 5 rounds, critique written in the PR). STEP 4 production public, URLs in the PR and submission/LINKS.md. STEP 5 submission/VIDEO_PLAN.md. STEP 6 submission documents (DEVPOST_FINAL.md max 900 words in the given section order, form answers, README first screen, GALLERY.md, JUDGE_QA.md, FRIDAY_CHECKLIST.md in Catalan).
- ENDLESS BACKLOG: another visual round on the weakest screen; micro-interactions; cold-start performance; more demo scenarios with tests; robustness tests; re-read the PR diff as a strict judge; refresh screenshots when the UI changes.
- REPORT: the PR description starts with a Catalan summary for Max. Notify Max in Catalan when live and at the end.

---

## B. Current state

### Live (public, no login)
| What | URL |
|---|---|
| App | https://actpath-eu.vercel.app |
| Judge view | https://actpath-eu.vercel.app/?mode=judge |
| Direct demos | `?demo=recruitment-screening`, `?demo=cv-formatting-tool`, `?view=explore` (add `&mode=judge`) |
| API | https://actpath-api.vercel.app/api/health |

`actpath.vercel.app` belongs to another Vercel account; the production domain is `actpath-eu.vercel.app` (alias `actpath-blue.vercel.app`).

### Vercel projects (team Skyrank)
| Project | id | Notes |
|---|---|---|
| `actpath` (web) | `prj_AEMshkD6jB52twttqaRFpuKrX60s` | Next.js. NOT linked to Git. Rewrites `/api/*` to `https://actpath-api.vercel.app` (`web/next.config.mjs`, override with `ACTPATH_API_ORIGIN`). Deployment Protection off. |
| `actpath-api` | `prj_2tfh3gmJSt9VON79c0NKqh7NXeC6` | Linked to the GitHub repo, but its Ignored Build Step is `[ -f build.sh ] && exit 1 \|\| exit 0`, so Git pushes without a root `build.sh` are skipped and cannot break production. Deployment Protection off. |

### Branch `claude-friday` (not on GitHub yet: the session had no push access)
All work is in commits on top of origin/main `71bbc24` (the patch file `actpath-claude-friday.patch` contains them). The last commit (time-travel "+N switch on" chip) is committed but NOT yet deployed to Vercel; everything before it is live.

What the branch adds:
- **API** (`api/friday.py`, wired at the end of `api/index.py`): `GET /api/act/search`, `GET /api/act/node`, `GET /api/duty/grounding`, `POST /api/law-change`, `GET /api/heldout`, five modern-Cypher saved questions merged into `/api/explore/*` (quantified paths, ANY SHORTEST, COUNT {}, EXISTS {}, text layer), and `provenance.cached` for memoised demo screens. Tests: `tests/test_friday_api.py`, `tests/test_api_robustness.py`.
- **pyproject.toml** now has `[project].dependencies` (fastapi, httpx, pydantic, relate-db, uvicorn). Root cause of the earlier API failure: Vercel's Python builder installs from pyproject.toml when it exists and ignored requirements-api.txt.
- **web/**: Next.js 15 App Router, TypeScript strict, Tailwind 4, Framer Motion, @xyflow/react, lucide-react, fonts from @fontsource (Bricolage Grotesque display, IBM Plex Sans/Mono). Components: Landing (live path card, counters from /api/benchmark, how-it-works, judge tour), Wizard (4 steps, intake matching scores in judge mode), Result (verdict + Verified drawer, time travel, duties by deadline with EUR-Lex and "Exact wording", law-change panel, what-if or link to the CV demo, evidence graph with Verdict path / Verdict and duties / Full graph, judge panel), WhatIf (diff graph, +N/-N), Explore (official text search + reader, saved questions), Judge (query list, store panel, capabilities, results incl. held-out, MCP), OG image.
- **deploy/vercel-api/**: `build.sh` and `vercel.json` used for the API deployment.
- **Docs**: `submission/DEVPOST_FINAL.md` (892 words + form answers), `VIDEO_PLAN.md`, `LINKS.md`, `JUDGE_QA.md`, `GALLERY.md`, `FRIDAY_CHECKLIST.md` (Catalan), `screenshots/web-00..08`, README first screen, `docs/PR_FRIDAY.md` (PR text with Catalan summary and critique log for rounds 1-5).

### Checks (last full run, all green)
ruff, mypy, pytest 258 passed + new tests, run_eval 30/30 / 808/808 / 0/17 / 45/45, validate_graph PASSED, web tsc + eslint + next build.

### How the Vercel deployments are built today (no Git)
- **API**: files deployed through the Vercel MCP `create_deployment`: `build.sh` downloads the public tarball of commit `71bbc24` (includes the 31 MB `.rl`), excludes tests/web, then `git apply --recount` every `overlay/*.diff` in order. Overlays uploaded: `overlay/01-changes.diff` (sha1 `a137d764c40ba55a7e7713022b10d911fb04d7ea`, 20826 bytes = `git diff 71bbc24 eb9cc3d -- api actpath`) and `overlay/02-friday.diff` (= `git diff eb9cc3d 42b4f78 -- api actpath`). Stub files: `vercel.json` (buildCommand `sh build.sh`, functions api/index.py includeFiles `{data,submission,actpath,scripts}/**`, rewrite `/api/(.*)` -> `/api/index`), `pyproject.toml` with deps, `.python-version` 3.12, `api/index.py` placeholder; project outputDirectory `public`.
- **Web**: base files of commit `5a9500a` (`web/`) referenced by sha, plus `patches/01.diff`..`06.diff` applied with `git apply --recount` in the build command `for p in patches/*.diff; do git apply --recount --whitespace=nowarn -v "$p" || exit 1; done && next build`. Patches: 01 `5a9500a..97b789f` sha `d2e35acd...`, 02 `97b789f..a0b3eef` sha `d04dc8f0...`, 03 `a0b3eef..6d1c673` sha `94952c54...`, 04 `6d1c673..7ef63cc` sha `d87aa3b0...`, 05 `7ef63cc..0f20425` sha `8e0b0d6d...`, 06 `0f20425..0ad400c` sha `dad6cf55...`.

### Not done / limitations
- No push, no PR yet (Max applies the patch or the new session pushes).
- No `submission/llm_baseline.md`, so no "LLM alone vs ActPath" table (brief: do not create baseline numbers yourself).
- Last commit (time-travel chip) not deployed.
- The Google Drive copy of the source was trashed; nothing was shared publicly.

---

## C. How to continue in the new session

1. Push: `git checkout -b claude-friday origin/main && git am actpath-claude-friday.patch && git push -u origin claude-friday` (use `git am --3way` if Codex pushed meanwhile). Open the PR "Friday: React app on Vercel (Claude)" with `docs/PR_FRIDAY.md` as description.
2. Switch Vercel to Git deployments (simpler than the patch scheme):
   - **web**: link project `actpath` to the repo with Root Directory `web`, framework Next.js, build command `next build` (remove the `patches/*.diff` build command). Production branch main; the `claude-friday` branch gets preview URLs. Keep Deployment Protection off.
   - **api**: either keep the file bundle, or deploy the repo root with the root `vercel.json` (now that pyproject.toml has the dependencies, plain Git deployments of the API should work). Before switching, remove the Ignored Build Step on `actpath-api` and check a preview with `web_fetch_vercel_url` on `/api/health`, `/api/screen` and `/api/act/search?q=human%20oversight`.
3. Deploy the last commit (time-travel chip) and confirm READY.
4. Continue the ENDLESS BACKLOG: another visual round on the weakest screen (the evidence graph "Full graph" view and the what-if diff graph are the densest), micro-interactions, more demo scenarios with tests, re-read the PR diff as a strict judge, refresh screenshots and GALLERY when the UI changes, keep DEVPOST_FINAL under 900 words.
5. Max's own tasks today: record the video from VIDEO_PLAN.md, fill Devpost from DEVPOST_FINAL.md and GALLERY.md, set GitHub About + website + topic `relate`, submit before 23:00 Barcelona (FRIDAY_CHECKLIST.md).
