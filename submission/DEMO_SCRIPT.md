# ActPath — live demo walkthrough

**Target runtime:** approximately 2:45 including the closing line (under three minutes). This is a spoken walkthrough script; it does not include or claim a recorded video.

## 0:00–0:35 · Sentence → Analyze → verdict and graph

In **Screen AI system**, type into **Describe your AI system**: “We deploy an AI system at work to rank job applicants and recommend interview shortlists. HR staff make the final decision.” Select **Analyze**. Show the orange **HIGH-RISK** verdict and the Evidence graph connecting Annex III point 4(a), the risk category, deployer duties, articles, and the current application date.

**Narration:** “I describe the system in one sentence and select Analyze. ActPath returns an orange high-risk screen and an evidence graph that connects the hiring use to its duties and dates.”

## 0:35–0:55 · Query provenance

Point to the line **Answered by N Relate Cypher queries**; `N` is the count for this screening. Open **Query provenance** and show query names, returned rows, elapsed milliseconds, and touched legal references. Mention that qualifying public deployers also have an Article 49(3) registration duty in the graph.

**Narration:** “The verdict tells me how many read-only Relate queries answered it. I can open the query provenance and see which legal references each query touched. The graph also models Article 49(3) for qualifying public deployers.”

## 0:55–1:45 · Law updates and portfolio chain

Open **Law updates** and select **Rehearse Digital Omnibus migration**. Show the before/after graph fingerprints and the direct and downstream impact table/graph. In the demo portfolio, CandidateMatch, CreditLens, and VoteReach are direct Annex III date impacts; HelpDesk AI and InboxGuard are downstream through CreditLens.

**Narration:** “Law updates rehearses the Omnibus date change on a disposable graph. CandidateMatch, CreditLens, and VoteReach are direct impacts. The dependency links carry the effect onward to HelpDesk AI and InboxGuard. The live legal graph and saved audit files are not changed by the rehearsal.”

## 1:45–2:45 · Ask ActPath

Open **Ask ActPath** and ask: “What are the dates for Annex III point 4(a)?” Show that it routes to `read_only_explorer`, returns the point-to-date rows, and displays the saved Relate session trajectory. Briefly point out that a system description instead routes to `run_audit`.

**Narration:** “I can ask a legal question in plain language. This date question goes to the read-only Explorer, while a description of an AI system goes through the audit tool. ActPath saves the tool call and its touched legal references in a Relate session graph.”

**Close:** “ActPath makes each screening traceable from user facts to connected legal evidence, with Relate storing the graph and the query history.”
