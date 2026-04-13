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

### Official scoring and Source removal

- Replaced the simplified scoring rubric with a deterministic 1-10 Canada List score mapping, excluding franchise adjustments for now.
- Removed the Source field from assessor prompts, runtime output rows, and the CSV schema.
- Added a safety check that stops runs from appending into a CSV file with an outdated header layout.

### Direct Gemini API integration

- Switched the assessor API integration from Hugging Face routing to direct Google Gemini API calls.
- Configured Agent 1 to use `gemini-2.5-flash-lite` and Agent 3 to use `gemini-3.1-flash-lite-preview`.
- Updated README.md and assessor instruction files to reflect Google AI Studio API key usage.

### External env launcher

- Added `run_with_gemini_env.ps1` to load the Gemini API key from an external env file outside the repository.
- Documented the default secrets-file path and usage pattern in README.md.

### Smoke-test runner hardening

- Switched the default local input workbook to `Well.ca_ProductList_test.xlsx`.
- Added retry/backoff for transient Gemini API failures and exposed batch-size control through the PowerShell launcher.
- Added `.gitignore` rules for generated Python cache files and `Well.ca_ProductList_Scored.csv`.
