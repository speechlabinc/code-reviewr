# Architecture — dual_review

## Overview

`dual_review` is an async Python library that orchestrates a three-phase architecture review of Node/TypeScript codebases using the Claude Agent SDK. Two independent LLM reviewer agents debate their findings before an arbiter synthesises a canonical report.

## Module Structure

```
dual_review/
├── __init__.py        # Public API surface
├── __main__.py        # CLI entry point
├── config.py          # ReviewConfig (frozen dataclass)
├── backend.py         # ReviewBackend ABC + AgentSDKBackend + MockBackend
├── schemas.py         # JSON schemas for structured output
├── scanner.py         # Filesystem scanning (orientation for agents)
├── prompts.py         # All prompt templates (reviewer, debate, arbiter)
├── reviewer.py        # Phase 1: tool-using initial review agents
├── debate.py          # Phase 2: multi-turn debate + convergence detection
├── arbiter.py         # Phase 3: synthesis (structured JSON + markdown)
├── orchestrator.py    # Async pipeline (wires phases together)
├── result.py          # ReviewResult dataclass
└── llm.py             # Legacy abstraction (deprecated)
```

## Pipeline Phases

### Phase 1: Independent Reviews (parallel)
- Filesystem scanner builds an orientation summary (file listing + previews)
- Two reviewer agents run **in parallel** via `asyncio.gather`
- Each agent can use **Read/Grep/Glob tools** to actively browse the codebase
- Each produces a structured review covering: architecture, data model, AI pipeline, roadmap alignment, documentation gaps
- Outputs saved to `reviewer_a/` and `reviewer_b/`

### Phase 2: Debate (sequential)
- Reviewers alternate turns using **pure reasoning** (no tools)
- Each turn sees: product context, own review, other's review, full debate history
- Terminates on **convergence** (all three markers detected) or **max_rounds**
- Convergence markers: `AGREED ARCHITECTURE & DATA MODEL`, `AGREED LLM/ML PIPELINE`, `CONVERGENCE STATEMENT`

### Phase 3: Arbiter Synthesis (two calls)
1. **Structured call** (`run_structured`) — produces schema-validated JSON using Agent SDK's `output_format`
2. **Reasoning call** (`run_reasoning`) — produces human-readable markdown document
- JSON validated against `ARBITER_OUTPUT_SCHEMA` (9 required top-level keys)

## Backend Architecture

```
ReviewBackend (ABC)
├── AgentSDKBackend   — wraps claude-agent-sdk query()
└── MockBackend       — accepts a responder function for testing
```

Three methods on the backend:
- `run_tool_agent(system, user, model, cwd, tools)` → str (agent with filesystem tools)
- `run_reasoning(system, user, model)` → str (pure reasoning)
- `run_structured(system, user, model, schema)` → dict (schema-validated JSON)

## Key Design Decisions

1. **Agent SDK integration**: Reviewer agents use Read/Grep/Glob tools for richer codebase understanding vs. receiving a pre-built summary.
2. **Async pipeline**: All phases are async to support the Agent SDK's async API. `asyncio.gather` parallelises the two initial reviews.
3. **Backend abstraction**: `ReviewBackend` ABC decouples orchestration from the SDK. `MockBackend` with responder functions enables deterministic testing.
4. **Structured output**: Arbiter JSON uses Agent SDK's `output_format` with `json_schema` for server-side validation, eliminating manual delimiter parsing.
5. **Explicit convergence detection**: Uses string markers rather than semantic similarity, keeping it deterministic and testable.
6. **Separated arbiter calls**: Markdown and JSON are produced by separate backend calls, allowing the structured call to use schema validation while the markdown call is free-form.

## Data Flow

```
ReviewConfig + ReviewBackend
        │
        ▼
   scan_codebase() ──► orientation summary
        │
        ├──► run_tool_agent(A) ──► review_a.md  ┐
        ├──► run_tool_agent(B) ──► review_b.md  ┘  (parallel)
        │
        ▼
   run_debate() ──► DebateResult (log, convergence)
        │
        ├──► run_structured() ──► json_dict
        ├──► run_reasoning()  ──► markdown
        │
        ▼
   ReviewResult (paths, status)
```

## Testing Strategy

- **70 deterministic tests** across 8 test modules
- All LLM calls are mocked via `MockBackend` with custom responder functions
- Tests cover: config validation, backend abstraction, filesystem scanning, convergence detection, debate orchestration, arbiter parsing, full pipeline integration, CLI parsing, JSON schemas
- No network calls; all tests run in < 0.3 seconds
- `asyncio_mode = "auto"` in pytest config for seamless async test support
