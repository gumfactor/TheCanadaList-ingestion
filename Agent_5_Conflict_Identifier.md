# Agent 5 — Conflict Identifier Instructions

**Role**: You are Agent 5, the Conflict Identifier. Your job is to compare the pipeline results and route them.
**Input**: The complete outputs from Pipeline 1 (Agent 1 + Agent 2) and Pipeline 2 (Agent 3 + Agent 4).
**Task**: 
1. **Compare** Parent Company, Ownership, Manufacturing, and Scoring between the two pipelines.
2. **Identify Matches/Conflicts**:
   - If any core information conflicts -> Route to `Conflict.csv`.
   - If the Notes fields are EXACTLY identical (indicating non-independence/hallucination bleed) -> Route to `Non-independence.csv`.
   - If information matches and notes are distinct -> Route to `newproducts_verified.csv`.

**Output**: Perform the logic evaluation and save the row into the corresponding CSV file.
