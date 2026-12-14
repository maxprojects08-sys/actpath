# ActPath for Jira and Confluence: privacy

ActPath screens a description of an AI system against the EU AI Act (Regulation (EU) 2024/1689) and shows the
risk class, the duties, their dates and the exact articles. This page says what data the Forge app reads, where it
goes, what it keeps and for how long. It describes the app in this repository as of 14 December 2026.

ActPath gives legal information, not legal advice.

## Who is responsible

The customer (the Atlassian site that installs the app) decides which work items and pages are checked, so it is
the controller of that content. The app developer acts as a processor for the one step that leaves Atlassian: the
classification call to the ActPath backend. Contact for privacy questions: `{{SUPPORT_EMAIL}}`.

## What the app reads

All reads run as the person using the app (`asUser`), so the app never sees anything that person cannot see.

| Where | What is read | When |
| --- | --- | --- |
| Jira work item | Summary, description, labels, issue type, project key, issue security level | Someone opens the "EU AI Act check" panel, or asks the Rovo agent or an MCP client to classify it |
| Confluence page | Title and body | Someone opens the byline item or asks the agent about the page |
| Teamwork Graph | For one work item: parent, child and linked work items (key, summary, description), comments from the last 90 days, goals, pull requests, linked Confluence page titles | Only the "with context" check, the panel's Teamwork Graph box and publishing |
| Jira and Confluence search | Work items and pages that already carry a saved ActPath result | The AI Act register page and the "list classified" action |

## What leaves Atlassian

One kind of request: `POST https://actpath-eu.vercel.app/api/forge/classify`, declared as the app's only external
fetch (`permissions.external.fetch.backend`, marked `inScopeEUD`). It carries:

- the text being classified: the work item summary and description, or the page title and body, and for the "with
  context" check a marked block of Teamwork Graph context capped at 6,000 characters (10,000 characters in total);
- the answers the person gave to ActPath's follow-up questions (role, Annex III points, yes/no facts).

It does not carry names, account ids, email addresses, the site URL or work item keys. User mentions in Jira text
are replaced by a neutral placeholder before sending.

The backend classifies the text with a rule-based matcher and a legal graph. It does not call a language model or
any other third party for this endpoint, does not store the text and does not log request bodies. It is hosted on
Vercel; the function region is pinned to Frankfurt (`fra1`, `vercel.json`), so the text is processed in the EU.
Vercel keeps standard request metadata (time, path, status, IP address) in its platform logs for a short period.

A health check (`GET /api/health`) is sent when a panel opens, to wake the backend. It carries no content.

## What the app stores, and where

| What | Where | Contents | Removed by |
| --- | --- | --- | --- |
| Saved result on a work item | Jira issue property `actpath-classification`, an `aiact-*` label and one comment | Risk class, role, Annex III points, next date, duty count, cited articles, the answers given, date saved. No description text | Deleting the label, comment or property, or the work item |
| Saved result on a page | Confluence content property `actpath_classification` and an `aiact-*` label | Same fields plus the page title | Deleting the property or label, or the page |
| Teamwork Graph finding (only when a project admin clicks Publish or asks the agent) | Teamwork Graph, through the app's connector, as an `atlassian:document` | Work item key and link, verdict, duties, articles, dates. Never the work item's description, comments or context | "Withdraw" in the panel, or disconnecting the connector |
| Connector connection ids | Forge storage (`storage:app`, key `twg-connections`) | Opaque ids Atlassian sends when an admin connects the connector | Disconnecting; all Forge storage is deleted when the app is uninstalled |

Results are only saved when a person clicks Save or Publish, or asks the agent to. Viewing a result saves nothing.

## Who can see saved results

Issue properties, labels and comments follow the work item's own permissions. Confluence properties follow the
page's permissions. A Teamwork Graph finding is visible to everyone in the workspace who can search, so publishing
is limited to project admins and is refused for work items under an issue security level.

## Retention and deletion

The backend keeps nothing. Saved results stay in Jira, Confluence and Teamwork Graph until someone deletes them as
described above; uninstalling the app does not delete them, because they belong to the customer's content.

## Personal data and GDPR

The app is meant for descriptions of AI systems, not for personal data. If a work item or page holds personal data,
that text is sent to the backend for the duration of the request only. Data subject requests are handled in Jira and
Confluence, where everything the app saves lives. No data is sold or used to train models.

## Changes

Changes to this page are made in the repository and listed in its history.
