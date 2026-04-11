# TODO

## Phase 1

- [ ] **[TOP PRIORITY]** Test Gemini Flash and Gemma 4 as assessor models — evaluate output quality, API availability, and rate limits before committing to a final model pairing.
- [ ] Use two different models for Pipeline 1 and Pipeline 2 (e.g. Gemini Flash for Agent 1, Gemma 4 for Agent 3) to improve epistemic independence between the pipelines.
- [ ] Replace the current scoring rubric (+5 ownership, +5 manufacturing) with the official Canada List scoring methodology.
- [ ] Replace the hardcoded `HF_API_KEY` in `run_agents.py` with `os.environ.get("HF_API_KEY")` to avoid credential exposure.
- [ ] Remove all automated conflict resolution logic — conflicting products should be flagged for human review only, with no auto-resolved final values written.
- [ ] Replace hardcoded column indices in `run_agents.py` (currently `row[14]`, `row[7]`, `row[2]`) with dynamic header row lookup by column name, so spreadsheet changes don't silently map to wrong fields.
- [ ] Replace Excel output entirely with CSV — process and append one product at a time to a single master CSV, eliminating batching logic, `merge_batches.py`, and the `openpyxl` dependency.
- [ ] Remove the Source field from agent prompts and output — it produces hallucinated URLs without web search. Reintroduce in Phase 2 alongside web search capability.

## Phase 1.5

- [ ] Run Gemma 4 locally — download model weights and switch from HF API to local inference. Candidate variants: 12B (fits in ~8GB VRAM with 4-bit quantization) or the MoE variant (large total params but low active params — potentially best quality-per-watt on a laptop). Use GGUF quantized weights via llama.cpp or Ollama (original `run_agents.py` already used Ollama so infrastructure is partially in place).

## Phase 2

- [ ] Give assessor agents web search capability so answers are grounded in real sources rather than training data, eliminating hallucinated URLs in the Source field.
- [ ] Implement concurrent product processing (currently sequential with a 9s sleep per product) with per-worker rate limiting to dramatically reduce total pipeline runtime.
- [ ] Address GitHub Actions 6-hour job limit — at current throughput, runs of 25K+ products will exceed this. Options: self-hosted runner, chained workflow runs, or local execution.

- [ ] Add a "Foreign Franchise" field to the agent assessment output and incorporate the franchise scoring adjustment (−2 points for foreign-owned franchises) per the official Canada List scoring criteria.
