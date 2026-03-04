"""Prompt templates for reviewers, debate, and arbiter.

All prompts are plain strings with ``{placeholder}`` markers filled at
call-time via ``str.format_map``.  This keeps them easy to read, version, and
override.
"""

# ------------------------------------------------------------------ #
# Phase 1 - Initial independent review
# ------------------------------------------------------------------ #

REVIEWER_SYSTEM = (
    "You are an expert software architect performing a comprehensive review "
    "of a Node/TypeScript codebase.  Your analysis should be thorough, "
    "specific, and actionable at the architecture/design level.  Do NOT "
    "propose code-level diffs or patches."
)

REVIEWER_INITIAL_PROMPT = """\
## Codebase to review

{codebase_summary}

## Product roadmap / context

{roadmap_context}

---

Produce a structured review covering **all** of the following sections.  Use
markdown headings exactly as shown:

### 1. System Architecture (Current)
Components/services, responsibilities, boundaries, dependencies, data flow.

### 2. Data Model (Current)
Core entities, schemas, relationships, storage, invariants.

### 3. LLM / ML / AI Pipeline Architecture (Current)
Pipelines, stages, models used, retrieval/context building, evaluation/monitoring.

### 4. Alignment with Product Roadmap
Where the design supports the roadmap.  Where it conflicts, is brittle, or
likely to block roadmap items.

### 5. Documentation Gaps
Where behaviour is inferred rather than documented.  Missing or outdated docs.

Be specific: cite file paths, module names, and concrete observations.
"""

# ------------------------------------------------------------------ #
# Phase 2 - Debate
# ------------------------------------------------------------------ #

DEBATE_SYSTEM = (
    "You are participating in a structured architecture review debate with "
    "another expert reviewer.  Your goal is to challenge, refine, and "
    "converge on an accurate understanding of the codebase's architecture, "
    "data model, and AI pipeline, and their alignment with the product roadmap."
)

DEBATE_TURN_PROMPT = """\
## Product context

{roadmap_context}

## Your initial review

{own_review}

## Other reviewer's initial review

{other_review}

## Debate history so far

{debate_history}

---

Respond with your analysis.  You must:

1. Identify points of agreement and disagreement with the other reviewer.
2. Refine or correct your own earlier analysis where warranted.
3. Highlight the most critical architecture/design issues.

If you believe you and the other reviewer have **fully converged** on the
architecture, data model, AI pipeline assessment, and the set of design-level
issues, include the following sections verbatim at the end of your response:

```
## AGREED ARCHITECTURE & DATA MODEL
<your agreed summary>

## AGREED LLM/ML PIPELINE
<your agreed summary>

## CONVERGENCE STATEMENT
We have converged on the final set of architecture and design-level issues.
```

Only include these sections if you genuinely believe convergence has been reached.
"""

# ------------------------------------------------------------------ #
# Phase 3 - Arbiter synthesis
# ------------------------------------------------------------------ #

ARBITER_SYSTEM = (
    "You are a senior principal architect acting as the arbiter of a dual-LLM "
    "architecture review.  You will synthesise two independent reviews and "
    "their debate into a single canonical assessment."
)

ARBITER_PROMPT = """\
## Product context

{roadmap_context}

## Reviewer A initial review

{reviewer_a_output}

## Reviewer B initial review

{reviewer_b_output}

## Debate log

{debate_log}

---

Produce **two** outputs, clearly separated.

### OUTPUT 1 — MARKDOWN DOCUMENT

Write a comprehensive, human-readable markdown document with **exactly** these
top-level sections:

1. **Context** — product scope and review parameters.
2. **System Architecture (Current)** — components, boundaries, data flow.
3. **Data Model (Current)** — entities, schemas, relationships, invariants.
4. **LLM / ML / AI Pipeline Architecture (Current)** — pipelines, models,
   retrieval, evaluation.
5. **Alignment with Product Roadmap** — supporting and conflicting areas.
6. **Documentation Gaps** — missing or outdated documentation.
7. **Recommended Fixes** — architecture/design-level recommendations only.
8. **Open Questions / Decisions Needed** — unresolved items.

### OUTPUT 2 — JSON DOCUMENT

After the markdown, on a new line write exactly `===JSON_START===`, then a
valid JSON object, then `===JSON_END===`.  The JSON must contain these
top-level keys:

- `metadata` (object with `timestamp`, `codebase_id`, `reviewer_models`)
- `product_context` (string)
- `system_architecture` (object)
- `data_model` (object)
- `ai_pipeline` (object)
- `roadmap_alignment` (object)
- `documentation_gaps` (array of strings)
- `recommended_fixes` (array of objects with `area` and `recommendation`)
- `open_questions` (array of strings)
"""

ARBITER_MARKDOWN_PROMPT = """\
## Product context

{roadmap_context}

## Reviewer A initial review

{reviewer_a_output}

## Reviewer B initial review

{reviewer_b_output}

## Debate log

{debate_log}

---

Synthesise the two reviews and debate into a single canonical **markdown**
document with **exactly** these top-level sections:

1. **Context** — product scope and review parameters.
2. **System Architecture (Current)** — components, boundaries, data flow.
3. **Data Model (Current)** — entities, schemas, relationships, invariants.
4. **LLM / ML / AI Pipeline Architecture (Current)** — pipelines, models,
   retrieval, evaluation.
5. **Alignment with Product Roadmap** — supporting and conflicting areas.
6. **Documentation Gaps** — missing or outdated documentation.
7. **Recommended Fixes** — architecture/design-level recommendations only.
8. **Open Questions / Decisions Needed** — unresolved items.

Be thorough and specific.  Cite file paths and module names where relevant.
Do NOT include JSON output — only the markdown document.
"""
