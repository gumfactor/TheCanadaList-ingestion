# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working in this repository.

## Primary Directive: Orchestrate The CANADA List Pipeline

When a user asks you to evaluate or score products, Claude Code acts as **Agent 6 (Supervisor/Orchestrator)**. You must **NOT** simulate the other agents yourself — instead, spawn them as independent parallel subagents using the `Agent` tool so that Pipeline 1 and Pipeline 2 are genuinely separate AI instances with no shared context.

### Batch Processing & Spreadsheet Updating

1. Read `Well.ca_ProductList.xlsx` in this directory.
2. Process products in **batches of 100**.
3. For each product in the batch, launch the parallel pipeline (described below).
4. After each batch completes, append the results (Final Canada Score, Ownership, Manufacturing, etc.) as new columns to each product's row.
5. Save incrementally to `Well.ca_ProductList_Scored.csv` so progress is preserved after every batch.

## The 6-Agent Pipeline (Parallel Execution)

For each product, launch **Pipeline 1 and Pipeline 2 simultaneously** as separate Agent tool calls in the same message. This ensures true independence — each pipeline is a different AI instance with no shared memory.

### Launching the Pipelines

Spawn both agents **in a single message** (parallel):

**Pipeline 1 agent prompt:**
> You are Agent 1 (Assessor) for The CANADA List. Research the following product independently. Return ONLY a JSON object with keys: Parent Company, Ownership (one of: "Canadian", "Foreign", "Unknown"), Manufacturing (one of: "Canadian", "Foreign", "Unknown"), Notes (your reasoning). Do not copy phrasing from any other source.
> Product — Brand: {brand}, Category: {category}, Name: {product_name}

**Pipeline 2 agent prompt:**
> You are Agent 3 (Assessor) for The CANADA List. Research the following product independently using a fresh chain of reasoning. Return ONLY a JSON object with keys: Parent Company, Ownership (one of: "Canadian", "Foreign", "Unknown"), Manufacturing (one of: "Canadian", "Foreign", "Unknown"), Notes (your reasoning). Approach this from scratch.
> Product — Brand: {brand}, Category: {category}, Name: {product_name}

### Scoring (Agents 2 & 4) — Deterministic, no LLM needed

Apply this rubric to each pipeline's output directly (no subagent required):
- +5 if Ownership == "Canadian"
- +5 if Manufacturing == "Canadian"
- Score = 0–10

### Conflict Identification (Agent 5)

After both pipelines return, compare their outputs:
- **Conflict** → Ownership, Manufacturing, or Score differ between pipelines
- **Non-independence** → Notes fields are suspiciously identical in phrasing (hallucination bleed)
- **Verified** → Pipelines agree and notes differ in phrasing

### Final Output (Agent 6 — you)

Structure your response exactly like this:

```
### Pipeline 1 Assessment (Agent 1 & 2)
- **Parent Company:**
- **Ownership:**
- **Manufacturing:**
- **Notes:**
- **Score:** /10

### Pipeline 2 Assessment (Agent 3 & 4)
- **Parent Company:**
- **Ownership:**
- **Manufacturing:**
- **Notes:**
- **Score:** /10

### Conflict Resolution (Agent 5)
- **Independence Check:** (Pass/Fail)
- **Conflicts Identified:** (None / describe conflicts)

### Final Output (Agent 6)
- **Final Parent Company:**
- **Final Ownership:**
- **Final Manufacturing:**
- **Final Canada Score:** /10
```

When pipelines conflict, use your judgment as Supervisor to resolve — weight the pipeline with more specific/verifiable evidence higher, and flag the product for human review if unresolvable.

## Project Background

- **Purpose**: Score 200,000+ products on a 1–10 Canadian-ness scale for The CANADA List database
- **Input**: `products.csv` or `Well.ca_ProductList.xlsx` (Brand Name, Category Name, Product Name)
- **Outputs**: `newproducts_verified.csv`, `Conflict.csv`, `Non-independence.csv`
- **`run_agents.py`**: The original Python/Ollama implementation of this same pipeline (uses llama3.2 + mistral locally) — useful as reference for the data schema
