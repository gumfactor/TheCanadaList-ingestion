# Changelog

Record notable repository changes here. Add an entry for each major commit.

## 2026-04-11

### Workflow setup
- Added worklog.md and changelog.md.
- Added AGENTS.md with instructions to maintain both files and commit after each major development step.

### Secure credentials and dynamic workbook lookup
- Updated run_agents.py to read HF_API_KEY from the environment instead of a hardcoded token.
- Replaced fixed workbook column indexes with header-based lookup for brand, category, and product name fields.

### Human review flow and CSV output
- Updated run_agents.py to leave final fields blank when assessor pipelines conflict or fail the independence check.
- Switched output from batch Excel workbooks to append-only CSV output in Well.ca_ProductList_Scored.csv.
- Removed merge_batches.py and refreshed README.md to match the new CSV-based workflow.