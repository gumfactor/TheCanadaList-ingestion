# AGENTS.md

Repository-wide working instructions for coding agents.

## Workflow expectations

- Update [worklog.md](worklog.md) before each major commit with implementation notes, validation performed, and any follow-up items.
- Update [changelog.md](changelog.md) for each major commit with a concise summary of the user-visible or repository-relevant changes.
- Create a git commit after each major development step once the step is coherent and validated.
- Keep commits scoped to the step just completed; do not bundle unrelated work.

## Change discipline

- Prefer small, reviewable commits over large mixed changes.
- Validate the affected code path before committing whenever practical.
- If a step leaves known gaps, document them in [worklog.md](worklog.md) before committing.