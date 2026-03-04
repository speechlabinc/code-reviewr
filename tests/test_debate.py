"""Tests for debate orchestration and convergence detection."""

from __future__ import annotations

import pytest

from dual_review.backend import MockBackend
from dual_review.debate import DebateResult, detect_convergence, run_debate
from tests.conftest import converging_responder, non_converging_responder


class TestDetectConvergence:
    def test_all_markers_present(self) -> None:
        text = (
            "Some preamble.\n\n"
            "## AGREED ARCHITECTURE & DATA MODEL\nStuff.\n\n"
            "## AGREED LLM/ML PIPELINE\nMore stuff.\n\n"
            "## CONVERGENCE STATEMENT\nWe have converged on the final set of "
            "architecture and design-level issues.\n"
        )
        assert detect_convergence(text) is True

    def test_missing_one_marker(self) -> None:
        text = (
            "## AGREED ARCHITECTURE & DATA MODEL\nStuff.\n\n"
            "## CONVERGENCE STATEMENT\nWe have converged.\n"
        )
        assert detect_convergence(text) is False

    def test_no_markers(self) -> None:
        assert detect_convergence("Just a normal response.") is False

    def test_case_insensitive(self) -> None:
        text = (
            "## agreed architecture & data model\nOK.\n"
            "## agreed llm/ml pipeline\nOK.\n"
            "## convergence statement\nConverged.\n"
        )
        assert detect_convergence(text) is True


class TestRunDebate:
    @pytest.mark.asyncio
    async def test_converges_before_max_rounds(self) -> None:
        backend = MockBackend(responder=converging_responder(converge_on_round=2))
        result = await run_debate(
            backend=backend,
            model_a="model-a",
            model_b="model-b",
            review_a="Review A text.",
            review_b="Review B text.",
            roadmap_context="Roadmap.",
            max_rounds=5,
        )
        assert result.converged is True
        assert result.termination_reason == "converged"
        assert result.rounds_completed <= 5
        assert "CONVERGENCE STATEMENT" in result.log

    @pytest.mark.asyncio
    async def test_reaches_max_rounds_without_convergence(self) -> None:
        backend = MockBackend(responder=non_converging_responder())
        result = await run_debate(
            backend=backend,
            model_a="model-a",
            model_b="model-b",
            review_a="Review A.",
            review_b="Review B.",
            roadmap_context="Roadmap.",
            max_rounds=3,
        )
        assert result.converged is False
        assert result.termination_reason == "max_rounds"
        assert result.rounds_completed == 3

    @pytest.mark.asyncio
    async def test_single_round_max(self) -> None:
        """Even with max_rounds=1, both A and B get a turn."""
        backend = MockBackend(responder=non_converging_responder())
        result = await run_debate(
            backend=backend,
            model_a="a",
            model_b="b",
            review_a="RA",
            review_b="RB",
            roadmap_context="",
            max_rounds=1,
        )
        assert result.rounds_completed == 1
        assert result.converged is False
        assert "Reviewer A" in result.log
        assert "Reviewer B" in result.log

    @pytest.mark.asyncio
    async def test_debate_log_contains_round_headers(self) -> None:
        backend = MockBackend(responder=non_converging_responder())
        result = await run_debate(
            backend=backend,
            model_a="a",
            model_b="b",
            review_a="RA",
            review_b="RB",
            roadmap_context="",
            max_rounds=2,
        )
        assert "### Round 1 — Reviewer A" in result.log
        assert "### Round 1 — Reviewer B" in result.log
        assert "### Round 2 — Reviewer A" in result.log

    @pytest.mark.asyncio
    async def test_convergence_on_reviewer_a_turn(self) -> None:
        """If reviewer A converges, we stop before reviewer B takes a turn."""
        convergence_text = (
            "Agreed.\n\n"
            "## AGREED ARCHITECTURE & DATA MODEL\nDone.\n"
            "## AGREED LLM/ML PIPELINE\nDone.\n"
            "## CONVERGENCE STATEMENT\nWe have converged on the final set of "
            "architecture and design-level issues.\n"
        )

        def instant_converge(method: str, system_prompt: str, user_prompt: str) -> str:
            return convergence_text

        backend = MockBackend(responder=instant_converge)
        result = await run_debate(
            backend=backend,
            model_a="a",
            model_b="b",
            review_a="RA",
            review_b="RB",
            roadmap_context="",
            max_rounds=5,
        )
        assert result.converged is True
        assert result.rounds_completed == 1
        # Only one call was made (A's turn); B never ran.
        assert len(backend.calls) == 1

    @pytest.mark.asyncio
    async def test_models_passed_correctly(self) -> None:
        backend = MockBackend(responder=non_converging_responder())
        await run_debate(
            backend=backend,
            model_a="my-model-alpha",
            model_b="my-model-beta",
            review_a="RA",
            review_b="RB",
            roadmap_context="",
            max_rounds=1,
        )
        models_used = [c["model"] for c in backend.calls]
        assert "my-model-alpha" in models_used
        assert "my-model-beta" in models_used
