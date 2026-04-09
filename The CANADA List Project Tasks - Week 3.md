# The CANADA List — Project Tasks

## Job: Obtain Vendor URLs and Images / Image URLs for Existing Products

**Problem**
- We currently have ~7,500 products on the list.
- Some products contain images (Product Image field) and vendor URLs (Merchant1 URLs field), but most do not.

**Task**
- Populate as many existing products as possible with:
  - Vendor URLs
  - Image URLs

**Details**
- All Vendor Catalogs received (e.g., Well.ca, Voila groceries, Mountain Equipment Co-op, etc.) contain:
  - Image URLs
  - Vendor / affiliate URLs

- The first and easiest method is to extract this information directly from these catalogs.

- This requires developing a **matching process** that:
  - Matches existing products in The CANADA List database
  - With products in the ~20 Vendor Catalogs currently available.

- If a match is found:
  - Grab the Image URL and Vendor URL from the Vendor Catalog.
  - Insert them into the correct row in The CANADA List `.csv`.

- There will likely be additional products that do **not exist in any current Vendor Catalogs**.

- In those cases:
  - A Vendor URL is **not required**.
  - However, obtaining an **image or image URL** is still highly desirable so the product image can be displayed on the site.

- This likely requires:
  - Scraping the web for appropriate images
  - Or identifying another image source.

- Once obtained:
  - Place the Image URL into the appropriate row in The CANADA List `.csv`.

**This week’s objective**
- Match existing products **as accurately and comprehensively as possible** to our Vendor Catalogs.

---

## Job: Build an Agentic Assessment / Scoring / Validation Process

**Problem**
- We have **200,000+ products** to assess and add to The CANADA List.
- Before being added, each product must be assessed for:
  - Ownership characteristics
  - Manufacturing characteristics
  - A score based on The CANADA List **1–10 scoring rubric**

- The current process has been fairly **manual**, which makes it:
  - Inefficient
  - Error-prone
  - Difficult to replicate
  - Difficult to audit and log

**Task**
- Develop an **agentic workflow** capable of accurately:
  - Assessing
  - Scoring
  - Verifying
  - Documenting

new products to be added to The CANADA List.

**Implementation approaches to explore**
- Agent.md prompting in **Codex / Claude Code**
- Using an agent-building platform (e.g., **LangGraph**) to construct a full workflow

- Each approach may differ in:
  - Cost
  - Efficiency
  - Reliability
  - Validity

- Testing both approaches should help identify the most effective path forward.

**Proposed workflow structure**

- **Agent 1 — Assessor #1**
  - Assesses products for **Ownership and Manufacturing characteristics**
  - Outputs:
    - Parent Company
    - Ownership
    - Manufacturing
    - Notes fields for The CANADA List

- **Agent 2 — Scorer**
  - Scores each product using the information from Agent 1
  - Does **not require AI**
  - Applies the CANADA List scoring rubric

- **Agent 3 — Assessor #2**
  - Performs the same assessment as Agent 1
  - Independent of Assessor #1
  - Outputs:
    - Parent Company
    - Ownership
    - Manufacturing
    - Notes

- **Agent 4 — Scorer**
  - Scores each product using the information from Agent 3
  - Does **not require AI**
  - Uses the CANADA List scoring rubric

- **Agent 5 — Conflict Identifier**
  - Compares the outputs from the two pipelines

  - If conflicting information exists in:
    - Parent Company
    - Ownership
    - Manufacturing
    - Scoring

    → Flag the entry and add it to **Conflict.csv**

  - If the **Notes fields are identical**

    → Flag and add to **Non-independence.csv**

  - All other entries

    → Add to **newproducts_verified.csv**

- **Agent 6 — Supervisor Agent (possible)**
  - Could assist with:
    - Workflow orchestration
    - Monitoring independence
    - Managing logging/output
  - Not yet confirmed as necessary.

**This week’s objective**

- **Arush**
  - Begin creating `.md` files that guide Codex / Claude Code to execute the workflow directly.

- **Anton / Asad**
  - Evaluate the **existing LangGraph structure** as the backbone for a full agentic workflow.

---

## Issues with the Existing LangGraph Structure

The current LangGraph workflow **does run end-to-end**, from ingestion to output.  
However, it has several known issues and has not yet been fully tested, optimized, or hardened.

**Validity issues**
- Agent 2 and Agent 3 currently receive only:
  - Brand Name
  - Category Name

- They **do not receive Product Name**, which likely:
  - Reduces accuracy
  - Increases hallucinations.

- Only **one scoring agent** currently exists.
  - A better structure would separate the scoring steps as described above.

- The workflow currently produces a large number of **“unknown” outputs**.
  - While preferable to hallucinations, the volume of unknown results is still problematic.

- There is currently **no Supervisor Agent**.
  - Not an immediate priority, but exploring its usefulness could be beneficial.

**Auditing / logging issues**
- A basic auditing/logging system exists but could be made **more systematic and comprehensive**.

- The workflow currently:
  - Saves all output to cache
  - Only outputs results **at the end of the process**

- This approach is:
  - Inefficient
  - Brittle

- Preferable structure:
  - Output results **during the workflow**, not only at the end.
  - This may be handled by a Supervisor or output-management agent.

**Efficiency / cost issues**
- No clear **cost estimate** currently exists for the full workflow.
- It is unclear whether **prompt caching** is being used.
- Prompts may require **optimization**.
- Input/output payloads may contain **unnecessary information** that could be trimmed to reduce token usage.