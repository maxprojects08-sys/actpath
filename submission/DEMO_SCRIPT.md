# ActPath — recorded demo walkthrough

**Demo video:** recorded Friday.
**Runtime:** 1:12 (under the 1:55 target). Type the opening sentence, select **Analyze**, and show the verdict and graph before moving to the other examples.

## 0:00–0:17 · Describe → Analyze → verdict and graph

Type into **Describe your AI system**: “We deploy an AI system at work to rank job applicants and recommend interview shortlists. HR staff make the final decision.” Select **Analyze**. The orange **HIGH-RISK** result appears, followed by the evidence graph connecting Annex III point 4(a), the risk category, the deployer duties, and the current application date.

**Narration/caption:** “Describe the system in one sentence. ActPath returns an orange high-risk screen and a path through the law, so you can inspect why it reached that result.”

## 0:17–0:34 · Evidence and Digital Omnibus date

Scroll to **Evidence graph** and show the connected point, category, duty, role, article, and date nodes. Show the date-impact path from 2 August 2026 to 2 December 2027 under Regulation (EU) 2026/1744.

**Narration/caption:** “The evidence graph connects the hiring point to its duties. The date path also shows the original date and the amended Annex III date.”

## 0:34–0:48 · Article 6(3) what-if

In **What if the facts change?**, enter that the system only checks whether an application file is complete and a human makes every hiring decision. Select **No significant risk of harm (including no material influence on the decision)** and **Narrow procedural task**, then press **Compare scenarios**. Show the green **NOT HIGH-RISK** result, the Article 6(4)/49(2) follow-up, and the before/after paths.

**Narration/caption:** “When the limited-task exception conditions are met, the path changes. The system still records the assessment and registration duties.”

## 0:48–1:01 · Transparency and prohibition

Use the **Choose a demo scenario** picker and **Load demo** for **Customer support chatbot**, then select **Analyze**. Show the yellow **TRANSPARENCY** result and the Article 53(1)(b) note for a third-party GPAI model. Load **School exam emotion monitoring** and analyze it to show the red **PROHIBITED** verdict under Article 5(1)(f).

**Narration/caption:** “The chatbot gets a transparency screen and a third-party model information note. Emotion monitoring in a school exam is marked prohibited.”

## 1:01–1:12 · Read-only Cypher and close

Open the **Explore the graph** tab, then press **Run read-only query**. Show its graph, table, and schema counts.

**Narration/caption:** “The graph is inspectable with read-only Cypher. ActPath makes legal screening traceable; Relate connects the evidence.”
