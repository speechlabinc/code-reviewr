"""Shared test fixtures and fake backend implementations."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Any

import pytest

from dual_review.backend import MockBackend, ReviewBackend
from dual_review.config import ReviewConfig


# ------------------------------------------------------------------ #
# Responder functions for MockBackend
# ------------------------------------------------------------------ #


def converging_responder(converge_on_round: int = 2) -> Any:
    """Return a responder function that converges on the given round.

    Tracks state via closure to count debate turns and decide when to converge.
    """
    state = {"call_count": 0, "debate_turns": 0}

    def responder(method: str, system_prompt: str, user_prompt: str) -> Any:
        state["call_count"] += 1

        # Arbiter structured output call.
        if method == "run_structured":
            return {
                "metadata": {
                    "timestamp": "2026-03-03T00:00:00Z",
                    "codebase_id": "test-repo",
                    "reviewer_models": ["claude-opus-4-6", "codex-latest"],
                },
                "product_context": "Test product context.",
                "system_architecture": {"summary": "Monolithic Express + React."},
                "data_model": {"summary": "PostgreSQL with core entities."},
                "ai_pipeline": {"summary": "Direct OpenAI API calls."},
                "roadmap_alignment": {"summary": "Partially aligned."},
                "documentation_gaps": ["Missing API docs", "No arch diagrams"],
                "recommended_fixes": [
                    {"area": "Architecture", "recommendation": "Consider microservices."},
                ],
                "open_questions": ["Should we migrate to a message queue?"],
            }

        # Arbiter markdown call (run_reasoning with "arbiter" in system prompt).
        if method == "run_reasoning" and "arbiter" in system_prompt.lower():
            return textwrap.dedent("""\
                # Architecture and Pipeline Review

                ## 1. Context
                Review of test-repo codebase.

                ## 2. System Architecture (Current)
                Monolithic Express + React frontend.

                ## 3. Data Model (Current)
                PostgreSQL with User, Project, Task.

                ## 4. LLM / ML / AI Pipeline Architecture (Current)
                Direct OpenAI API integration.

                ## 5. Alignment with Product Roadmap
                Partially aligned.

                ## 6. Documentation Gaps
                - Missing API docs
                - No architecture diagrams

                ## 7. Recommended Fixes
                - Consider microservices decomposition.

                ## 8. Open Questions
                - Should we migrate to a message queue?
            """)

        # Debate turn (run_reasoning with "debate" in system prompt).
        if method == "run_reasoning" and "debate" in system_prompt.lower():
            state["debate_turns"] += 1
            # Count rounds from debate history.
            round_count = user_prompt.count("### Round")
            effective_round = (round_count // 2) + 1

            if effective_round >= converge_on_round:
                return textwrap.dedent("""\
                    I agree with the other reviewer's refined analysis.

                    ## AGREED ARCHITECTURE & DATA MODEL
                    Monolithic Express + React frontend, PostgreSQL persistence.

                    ## AGREED LLM/ML PIPELINE
                    Direct OpenAI API integration with prompt chaining.

                    ## CONVERGENCE STATEMENT
                    We have converged on the final set of architecture and design-level issues.
                """)
            return "I see points of disagreement regarding the database layer. Let me elaborate…"

        # Initial review (run_tool_agent).
        if method == "run_tool_agent":
            return textwrap.dedent("""\
                ### 1. System Architecture (Current)
                The system uses a monolithic Express server with React frontend.

                ### 2. Data Model (Current)
                PostgreSQL with User, Project, and Task tables.

                ### 3. LLM / ML / AI Pipeline Architecture (Current)
                Uses OpenAI API directly with simple prompt chaining.

                ### 4. Alignment with Product Roadmap
                Current architecture partially supports the roadmap goals.

                ### 5. Documentation Gaps
                Missing API docs, no architecture diagrams.
            """)

        return "Mock response."

    return responder


def non_converging_responder() -> Any:
    """Return a responder that never signals convergence."""
    return converging_responder(converge_on_round=999)


def simple_responder(method: str, system_prompt: str, user_prompt: str) -> Any:
    """Minimal responder for basic tests."""
    if method == "run_structured":
        return {
            "metadata": {"timestamp": "2026-01-01T00:00:00Z", "codebase_id": "mock", "reviewer_models": []},
            "product_context": "Mock.",
            "system_architecture": {"summary": "Mock."},
            "data_model": {"summary": "Mock."},
            "ai_pipeline": {"summary": "Mock."},
            "roadmap_alignment": {"summary": "Mock."},
            "documentation_gaps": [],
            "recommended_fixes": [],
            "open_questions": [],
        }
    if method == "run_reasoning" and "arbiter" in system_prompt.lower():
        return "# Mock Review\n\nMock markdown content."
    return "Mock response."


# ------------------------------------------------------------------ #
# Filesystem fixtures
# ------------------------------------------------------------------ #


@pytest.fixture()
def tmp_repo(tmp_path: Path) -> Path:
    """Create a minimal fake Node/TS repo in a temp directory."""
    src = tmp_path / "src"
    src.mkdir()
    (src / "index.ts").write_text("export const main = () => console.log('hello');")
    (src / "utils.ts").write_text("export function add(a: number, b: number) { return a + b; }")
    (tmp_path / "package.json").write_text('{"name": "test-repo", "version": "1.0.0"}')
    (tmp_path / "tsconfig.json").write_text('{"compilerOptions": {"strict": true}}')

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "product_roadmap.md").write_text(
        "# Product Roadmap\n\n- Phase 1: MVP\n- Phase 2: Scale\n- Phase 3: AI features\n"
    )

    return tmp_path


@pytest.fixture()
def empty_repo(tmp_path: Path) -> Path:
    """A repo with no TypeScript files at all."""
    (tmp_path / "README.md").write_text("# Empty project")
    return tmp_path


@pytest.fixture()
def converging_backend() -> MockBackend:
    return MockBackend(responder=converging_responder(converge_on_round=2))


@pytest.fixture()
def non_converging_backend() -> MockBackend:
    return MockBackend(responder=non_converging_responder())
