# ActPath Forge app: deploy runbook

Everything here runs from `forge/` with `FORGE_EMAIL` and `FORGE_API_TOKEN` in the environment.
Never print the token or write it to a file.

## Facts

| Item | Value |
| --- | --- |
| App id | `ari:cloud:ecosystem::app/fd6b7919-80d6-43ce-a303-01f0496311c2` |
| Developer Space | ActPath, `17d568d5-c14b-425c-ba7f-cd4d4c7f9de9` |
| Demo site | https://one-atlas-swun.atlassian.net (Jira, Confluence, JSM, Rovo; expires 2027-03-14) |
| Console | https://developer.atlassian.com/console/myapps/fd6b7919-80d6-43ce-a303-01f0496311c2 |
| Backend | https://actpath-eu.vercel.app/api/forge/classify (deployed from `main`) |

## Everyday loop (development)

```bash
npm i -g @forge/cli            # not preinstalled in cloud sessions
cd forge && npm ci && npm test
forge deploy -e development --non-interactive
forge install --upgrade -e development -s one-atlas-swun.atlassian.net -p Jira --confirm-scopes --non-interactive
forge install --upgrade -e development -s one-atlas-swun.atlassian.net -p Confluence --confirm-scopes --non-interactive
forge install list             # both rows should say Up-to-date
forge logs -e development      # runtime errors from resolvers and actions
```

`scripts/deploy.sh` wraps the same steps (`FORGE_SITE=one-atlas-swun.atlassian.net ./scripts/deploy.sh`).

## Known gotchas

- **"Agent not allowed" (MANIFEST_INVALID_RULE).** Forge runs a server-side check on the `rovo:agent`
  prompt. It is not deterministic: the same prompt can pass and then fail. It reacted to the sentence
  "Every verdict ... must come from an ActPath action result". If it fails, retry the deploy once or
  twice; if it keeps failing, reword the most recently edited prompt sentence. `--no-verify` skips the
  local lint but not this server check.
- **Imports need extensions.** `forge/package.json` is `"type": "module"`, so the bundler wants
  `./RiskBadge.jsx`, not `./RiskBadge`. `test/import-extensions.test.js` guards this.
- **New scopes = major version.** Adding scopes makes a new major version; installs stay on the old one
  until `forge install --upgrade` (above) runs with `--confirm-scopes`.
- **Two products, two installs.** Jira and Confluence are separate installations; upgrade both.

## Going to production (for the judges' install link)

1. Make sure `main` has the backend endpoint and Vercel production answers:
   `curl -X POST https://actpath-eu.vercel.app/api/forge/classify -H 'content-type: application/json' -d '{"description":"CV screening"}'`
   must not return 404.
2. Deploy: `forge deploy -e production --non-interactive` (retry on "Agent not allowed").
3. Install on the demo site for the video:
   `forge install -e production -s one-atlas-swun.atlassian.net -p Jira --confirm-scopes --non-interactive`, then the same with `-p Confluence`.
   Uninstall the development installs first if you want only one copy visible
   (`forge uninstall -e development -s one-atlas-swun.atlassian.net -p Jira`).
4. **Max, in the developer console** (needs his browser login): app → Distribution → Distribution controls →
   Edit → choose **Sharing** → fill app details (vendor name, privacy policy URL, whether the app stores
   personal data: it sends issue/page text to the ActPath API, stores nothing beyond the issue property
   and Confluence content property) → Save. Select Jira and Confluence. Copy the **installation link**
   into the Devpost form and the README.
5. Test the link on a second site (any free developer site) as a judge would. Rovo agent needs a site with
   Rovo; say so in the judge instructions and point to the Jira panel and Confluence byline as the path that
   works everywhere.
6. Later fixes: `forge deploy -e production` updates minor versions automatically; a new scope needs
   `forge install --upgrade -e production ...` on each site, and judges' sites keep the old major until their
   admin accepts the update.

## Optional: Marketplace listing (bonus prize)

- An app with a license in the manifest or submitted for listing can't use the sharing link, so keep the
  shared (unlicensed) app for the judges and only submit a listing if there's time after Submit is ready.
- Needs a Marketplace partner (vendor) profile, a listing (name, tagline, icon 144x144, highlights, 3+
  screenshots, privacy policy and EULA URLs, support contact), and linking the Forge app in the console.
  A free app avoids pricing and licensing setup. Approval takes days, so the prize asks only for the listing
  link or the review ticket.
- All of this is console/browser work under Max's account.

Sources: [Distribute your apps](https://developer.atlassian.com/platform/forge/distribute-your-apps/),
[Listing Forge apps](https://developer.atlassian.com/platform/marketplace/listing-forge-apps),
[Provision a demo site](https://developer.atlassian.com/platform/forge/provision-a-demo-development-site/).
