# Atlassian Marketplace listing (draft)

Draft text and settings for the ActPath listing. Placeholders in `{{...}}` are filled in before submitting.
Limits are the Marketplace form's own; counts are checked against them below.

## Basics

| Field | Value |
| --- | --- |
| App name | ActPath: EU AI Act screening |
| Partner name | `{{PARTNER_NAME}}` |
| Hosting | Cloud (Forge) |
| Products | Jira, Confluence |
| Categories | Security & compliance; Project management |
| Keywords | EU AI Act, AI governance, compliance, risk assessment, AI register, Rovo, high-risk AI |
| Pricing | Free during launch |
| Logo | `forge/static/icons/actpath.svg` exported to 144x144 PNG |
| Banner | 1120x548 PNG from `codegeist/graphics/` (thumbnail) |
| Screenshots | 1840x900 PNG: issue panel with a high-risk result; question card; Teamwork Graph box with "Check again with this context"; AI Act register page; Confluence byline; Rovo agent answer |

## Summary (max 80 characters)

Check if your AI systems are high-risk under the EU AI Act, inside Jira.

(72 characters)

## Tagline (max 120 characters)

See the EU AI Act risk class, duties, dates and exact articles for every AI system your teams build or buy.

(107 characters)

## Highlights (three, each a title of max 50 characters and a short paragraph)

1. **Risk class and duties on the work item**
   Open a Jira work item or Confluence page about an AI system and see whether it is prohibited, high-risk,
   transparency-only or minimal, with the duties for your role, the date each applies and a link to the article.

2. **Asks instead of guessing**
   When a decisive fact is missing, such as whether you build the AI or use someone else's, ActPath asks one
   plain question. Save the answer and the result to the work item, searchable with JQL.

3. **Uses the work around it**
   With Teamwork Graph, ActPath reads the parent epic, linked work and recent comments, so a story that never says
   "hiring" is still recognised as part of a hiring system. The Rovo agent and MCP tools work the same way.

## More details (long description)

The EU AI Act applies in stages from 2025 to 2027, and teams need to know which of their AI systems it covers
before the dates arrive. ActPath brings that check to where the systems are described: Jira work items and
Confluence pages.

- **Panel and byline:** a verdict with the reason, the duties for providers or deployers, their application dates
  and EUR-Lex links to Regulation (EU) 2024/1689.
- **Saved and searchable:** save a result as a label, a comment and an issue property, then search
  `aiActRisk = "HIGH-RISK"` or `aiActNextDeadline <= "2027-12-31"`, or open the AI Act register page.
- **Rovo agent and MCP:** ask "Is this high-risk under the EU AI Act?" on a work item, or "What changes if we build
  it ourselves?", from Rovo Chat or any MCP client through Atlassian's Rovo MCP server.
- **Teamwork Graph:** classify a work item with its linked work, comments, goals and pages, and publish the finding
  so it can be found in Atlassian search (project admins only).

Every verdict is traced through a legal graph built from the official text, and each legal claim shows whether it
was verified against its source. ActPath gives legal information, not legal advice.

## Privacy and security

- Privacy policy URL: `{{PRIVACY_URL}}` (publish `forge/docs/PRIVACY.md`)
- Security page URL: `{{SECURITY_URL}}` (publish `forge/docs/SECURITY.md`)
- Data processing: the text being classified is sent to the ActPath backend (EU region, `fra1`) for the request
  only; nothing is stored outside the customer's Jira, Confluence and Teamwork Graph.
- Data residency: not applicable to the external call; app data lives in the customer's products and Forge storage.
- Answers for the Marketplace privacy and security tab: the app stores end-user data (results saved on work items
  and pages, in the customer's own products); it sends end-user data to one external host; it does not use
  third-party subprocessors beyond Vercel (hosting); it does not log content.

## Support

| Field | Value |
| --- | --- |
| Support URL | `{{SUPPORT_URL}}` |
| Support email | `{{SUPPORT_EMAIL}}` |
| Documentation URL | `{{DOCS_URL}}` (forge/README.md) |
| End user terms | `{{EULA_URL}}` |
| Support hours | Weekdays, 09:00 to 17:00 CET; answer within two working days |

## Before submitting

- [ ] Replace every `{{...}}` placeholder.
- [ ] Deploy to the production environment (`forge deploy -e production`) and generate the distribution link.
- [ ] Export the logo and banner PNGs at the sizes above; take screenshots on the demo site.
- [ ] Check the summary and tagline against the form's live character limits.
- [ ] Production backend serves `/api/forge/classify` from `fra1` (`curl -sI .../api/health` shows `fra1` in
      `x-vercel-id`).
