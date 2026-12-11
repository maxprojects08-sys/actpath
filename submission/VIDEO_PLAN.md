# ActPath demo video plan (target 1:50, hard limit 2:00)

Live app: https://actpath-eu.vercel.app (judge view: https://actpath-eu.vercel.app/?mode=judge)

Record at 1440x900, browser zoom 100%, in a private window. Speak slowly; captions repeat the key words.

| Time | Screen and click | Voice-over (simple spoken English) | Caption |
|---|---|---|---|
| 0:00-0:10 | Landing page, cursor still on the headline | "Meet Maria. She runs HR at a twelve-person startup in Barcelona. They use AI to sort job applicants. Her question: is our AI legal in the EU?" | Is my AI legal in the EU? |
| 0:10-0:18 | Point at the line "US companies too" | "And it is not only European companies. When an AI system's output is used in the EU, the Act covers its provider wherever it is, US companies included." | US companies too |
| 0:18-0:26 | Point at the three counters under the question box | "ActPath answers with a path through the law, not a guess. Thirty out of thirty verdicts right, and eight hundred and eight claims, each backed by a graph path." | Every answer is a graph path |
| 0:26-0:40 | Type in the big box: "We use an AI tool that ranks job applicants and shortlists them for interviews." Press Check. First question: pick "Recruit or select natural persons" | "Maria types one sentence. ActPath asks at most three easy questions. A keyword rule suggests the matching use in the Act; the graph rules decide." | One sentence in |
| 0:40-0:50 | Answer "Yes" (scores people), then "Yes, a person decides". Verdict card animates in | "High-risk. And here is why, in one sentence, with the articles behind it." | High-risk, with the reason |
| 0:50-1:02 | Duties tab: click the time-travel stops Today, then 2 Dec 2027 | "Now the best part. Time travel. Today only one duty applies. On the second of December 2027 six more switch on, because the Digital Omnibus moved that date." | Time travel through the law |
| 1:02-1:12 | Open the row "Put trained, empowered people in charge", click "Verified" | "Every duty is verified. One click re-runs the Cypher query and the path draws itself, straight to Article 26." | Verified: the path re-runs live |
| 1:12-1:16 | Click "Exact wording" on the same duty | "And this is the exact paragraph of the official text that creates the duty." | The exact paragraph |
| 1:16-1:32 | Click the "What if" tab, then "Open the what-if demo" (CV formatting tool), "What if" tab, toggle "It profiles people" | "Change one fact. A tool that only reformats CVs is not high-risk. Switch on profiling and it becomes high-risk: nineteen new duties appear, two disappear." | One fact flips the verdict |
| 1:32-1:44 | Toggle "Under the hood" in the header, open the "Under the hood" tab, open one Cypher block, then the Relate store panel | "For judges: every step is a parameterised Cypher query on one embedded Relate file, read-only. Timings, the store hash, both graph layers, and an MCP server so an agent can ask the same graph." | One Relate file. No API key. |
| 1:44-1:50 | Header "Explore the Act", click "human oversight", open Article 14 | "The whole Act is in the graph too. ActPath. Every answer is a path you can check. Links below." | actpath-eu.vercel.app |

## Shot checklist before recording

1. Open https://actpath-eu.vercel.app once and wait 5 seconds (warms the API).
2. Check that the recruitment result shows "High-risk" and "1 of 8 duties apply" today.
3. Check that the CV formatting tool flips from "Not high-risk" to "High-risk" with +19 and -2.
4. Close other tabs and notifications. Hide the bookmarks bar.

## Backup lines if something is slow

- "The engine runs on a serverless function, so the first answer takes a second; after that it answers in milliseconds."
