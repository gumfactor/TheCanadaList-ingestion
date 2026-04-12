# Worklog

Ongoing implementation notes. Update this file before each major commit with:
- What changed
- Why it changed
- Any validation performed
- Any follow-up or open questions

## 2026-04-11

### Workflow setup
- Created worklog and changelog files.
- Added repository-level agent instructions in AGENTS.md.
- Planned initial refactor sequence for security, data integrity, conflict handling, and CSV output.

### Secure credentials and dynamic workbook lookup
- Replaced the hardcoded Hugging Face token with HF_API_KEY environment variable usage in run_agents.py.
- Replaced hardcoded spreadsheet column indexes with header-based lookup for brand, category, and product name.
- Added a standard-library XLSX row reader so input mapping no longer depends on brittle column positions.
- Validated product loading against the live workbook by reading the first three products successfully.