# ActPath Project Instructions

## Language
- Write all source code, comments, documentation, interface copy, and submission materials in English.
- Communicate project status to the user in Catalan.

## Workflow
- Work through the phases listed in `PLAN.md` in order.
- Keep each phase focused. Update `PLAN.md` at the end of every phase and record meaningful implementation choices in `Decisions`.
- Run the relevant tests before marking a phase complete. Do not push a phase that has failing tests.
- Use small, descriptive commits. Push each completed phase to `main` once the repository remote is configured.
- Prefer a working end-to-end product over optional features.

## Legal accuracy
- Treat the EU AI Act as legal information, not legal advice.
- Attach an exact `source` citation to every legal graph node.
- Verify legal dates against official sources. Mark uncertain nodes with `needs_review: true`; do not guess.

## Privacy and secrets
- Never commit `.env`, API keys, tokens, personal audit records, or generated audit databases.
- Keep legal graph data separate from user audit records.
- LLM use must remain optional; the application must work without API credentials.
