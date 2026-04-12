# Changelog

Record notable repository changes here. Add an entry for each major commit.

## 2026-04-11

### Workflow setup
- Added worklog.md and changelog.md.
- Added AGENTS.md with instructions to maintain both files and commit after each major development step.

### Secure credentials and dynamic workbook lookup
- Updated run_agents.py to read HF_API_KEY from the environment instead of a hardcoded token.
- Replaced fixed workbook column indexes with header-based lookup for brand, category, and product name fields.