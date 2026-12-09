# ActPath — demo video script

**Target runtime:** 1:50 (the Relate hackathon requires a video of 1 to 2 minutes). Record at 1080p, browser zoom 110%, demo workspace already loaded. Speak slowly; each block is about 25 words per 10 seconds.

## 0:00–0:10 · Hook

Show the **Screen AI system** tab, empty.

**Narration:** "The EU AI Act is hundreds of cross-referenced rules. ActPath turns one sentence about your AI system into a traceable path through that law, stored in Relate."

## 0:10–0:40 · Sentence → verdict → evidence graph

Type: "We deploy an AI system at work to rank job applicants and recommend interview shortlists. HR staff make the final decision." Select **Analyze**. Show the orange **HIGH-RISK** card, then scroll to the evidence graph.

**Narration:** "It flags this as high-risk. Every conclusion comes from a Cypher path in a single Relate file: hiring use, Annex III point 4(a), risk category, deployer duties, articles, and the date each duty applies."

## 0:40–0:55 · Proof, not a guess

Point to **Answered by N Relate Cypher queries** and open **Query provenance**.

**Narration:** "The answer tells me how many read-only queries produced it, and which legal nodes each one touched. Each claim is re-checked against its path before it is shown."

## 0:55–1:25 · Law changes → blast radius

Open **Law updates** → **Rehearse Digital Omnibus migration**. Show the before/after fingerprints and the impact graph.

**Narration:** "When the law changes, ActPath replays the amendment on a disposable copy of the graph. Three systems in the portfolio are hit directly, and dependency paths carry the impact to two more."

## 1:25–1:45 · Ask the graph

Open **Ask ActPath** and ask: "What are the dates for Annex III point 4(a)?" Show the returned rows and the saved session trajectory.

**Narration:** "I can also just ask. The question is routed to a read-only Cypher query, and the tool call itself is saved as a Relate graph."

## 1:45–1:50 · Close

**Narration:** "ActPath: from one sentence to a provable path through the EU AI Act. Legal information, not legal advice."
