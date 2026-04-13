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

### Human review flow and CSV output

- Removed automatic final-value resolution for disputed assessments in run_agents.py.
- Conflicts now include parent-company mismatches and non-independent notes, and these rows are left blank in final output columns for manual review.
- Replaced styled Excel batch output with append-only CSV output written one product at a time to Well.ca_ProductList_Scored.csv.
- Removed merge_batches.py and updated the README to document CSV output and HF_API_KEY setup.
- Validated conflict handling and CSV writing with a direct Python snippet against the updated code.

### Official scoring and Source removal

- Replaced the simple +5 ownership / +5 manufacturing rubric with a deterministic 1-10 scorer aligned to the official Canada List scale, excluding franchise adjustments for now.
- Tightened the assessor output contract so Ownership and Manufacturing use normalized categories the scorer can map consistently.
- Removed the Source field from runtime outputs, assessor prompt files, and the unified CSV schema.
- Added validation to block appending to an older CSV file whose header no longer matches the current output schema.
- Validated representative score mappings and confirmed the new schema no longer emits source columns.

### Direct Gemini API integration

- Replaced Hugging Face router usage with direct Google Gemini `generateContent` calls over REST.
- Switched Agent 1 to `gemini-2.5-flash-lite` and Agent 3 to `gemini-3.1-flash-lite-preview` for assessor independence.
- Updated README and agent instruction files to document Google AI Studio API key setup and the active model pairing.
- Validated the Gemini request builder with a mocked `requests.post` call and confirmed JSON-mode generation config is sent.

### External env launcher

- Added `run_with_gemini_env.ps1` to load `GOOGLE_API_KEY` or `GEMINI_API_KEY` from an external env file outside the repo.
- Defaulted the helper to `C:\Users\100505118\Dev\Secrets\TheCanadaList\gemini.env` while still allowing an override path.
- Updated README with launcher usage and the expected env file format.
- Validated the PowerShell script and README for editor-reported errors.

### Smoke-test runner hardening

- Switched the default local input workbook in `run_agents.py` to `Well.ca_ProductList_test.xlsx` for safer trial runs.
- Added retry/backoff around transient Gemini failures such as `429`, `500`, `502`, `503`, and `504`.
- Extended `run_with_gemini_env.ps1` to accept `-BatchSize` and to use the workspace virtualenv Python explicitly.
- Added `.gitignore` entries for generated Python cache files and the scored CSV output.
