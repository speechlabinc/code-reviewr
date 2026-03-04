# System Design — dual_review

## Purpose

Provide a reusable Python library + CLI for running dual-LLM architecture reviews of Node/TypeScript codebases, producing canonical human-readable and machine-readable outputs.

## Component Responsibilities

| Component | Responsibility |
|---|---|
| `config.py` | Immutable configuration; validation |
| `llm.py` | Provider-agnostic LLM interface |
| `scanner.py` | Filesystem traversal; file loading; roadmap loading |
| `prompts.py` | All prompt templates (separated from logic) |
| `reviewer.py` | Single-reviewer initial pass |
| `debate.py` | Multi-turn debate orchestration; convergence detection |
| `arbiter.py` | Synthesis; markdown+JSON parsing and validation |
| `orchestrator.py` | Pipeline coordinator; file I/O |
| `result.py` | Structured result object |
| `__main__.py` | CLI argument parsing; entry point |

## Extension Points

- **Custom LLM backends**: Subclass `LLMClient` (see `llm.py`)
- **Custom convergence criteria**: Override `detect_convergence()` in `debate.py`
- **Additional file types**: Extend `code_extensions` in `ReviewConfig`
- **Custom prompts**: Replace templates in `prompts.py`

## Constraints

- Python 3.10+ required (uses `X | Y` union syntax, `match` not used)
- No external runtime dependencies (stdlib only)
- pytest required only for testing
