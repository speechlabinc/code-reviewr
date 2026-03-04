"""Integration-level tests for the full orchestration pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dual_review.backend import MockBackend
from dual_review.config import ReviewConfig
from dual_review.orchestrator import run_review
from dual_review.result import ReviewResult
from tests.conftest import converging_responder, non_converging_responder, simple_responder


class TestRunReviewEndToEnd:
    """Full pipeline tests using MockBackend with converging responder."""

    @pytest.mark.asyncio
    async def test_produces_all_output_files(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            roadmap_path=str(tmp_repo / "docs" / "product_roadmap.md"),
            output_dir=str(output_dir),
            max_debate_rounds=3,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=2))
        result = await run_review(cfg, backend=backend)

        assert result.reviewer_a_dir.is_dir()
        assert result.reviewer_b_dir.is_dir()
        assert result.debate_log_path.is_file()
        assert result.final_markdown_path.is_file()
        assert result.final_json_path.is_file()

        assert (result.reviewer_a_dir / "initial_review.md").is_file()
        assert (result.reviewer_b_dir / "initial_review.md").is_file()

    @pytest.mark.asyncio
    async def test_result_convergence_status(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=5,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=2))
        result = await run_review(cfg, backend=backend)

        assert result.converged is True
        assert result.termination_reason == "converged"

    @pytest.mark.asyncio
    async def test_non_convergence(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=2,
        )
        backend = MockBackend(responder=non_converging_responder())
        result = await run_review(cfg, backend=backend)

        assert result.converged is False
        assert result.termination_reason == "max_rounds"
        assert result.debate_rounds_completed == 2

    @pytest.mark.asyncio
    async def test_final_json_is_valid(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=3,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=2))
        result = await run_review(cfg, backend=backend)

        raw = result.final_json_path.read_text()
        data = json.loads(raw)
        assert "metadata" in data
        assert "system_architecture" in data
        assert "recommended_fixes" in data

    @pytest.mark.asyncio
    async def test_final_markdown_has_content(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=3,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=2))
        result = await run_review(cfg, backend=backend)

        md = result.final_markdown_path.read_text()
        assert len(md) > 50
        assert "Architecture" in md

    @pytest.mark.asyncio
    async def test_debate_log_written(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=3,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=2))
        result = await run_review(cfg, backend=backend)

        log = result.debate_log_path.read_text()
        assert len(log) > 0

    @pytest.mark.asyncio
    async def test_summary_string(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=3,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=2))
        result = await run_review(cfg, backend=backend)

        summary = result.summary()
        assert "Converged" in summary
        assert "Debate rounds" in summary

    @pytest.mark.asyncio
    async def test_initial_reviews_run_in_parallel(self, tmp_repo: Path) -> None:
        """Verify that both reviewer agents are invoked."""
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=2,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=1))
        await run_review(cfg, backend=backend)

        tool_agent_calls = [c for c in backend.calls if c["method"] == "run_tool_agent"]
        assert len(tool_agent_calls) == 2  # Both reviewers


class TestRunReviewEdgeCases:
    @pytest.mark.asyncio
    async def test_empty_repo_still_runs(self, empty_repo: Path) -> None:
        output_dir = empty_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(empty_repo),),
            output_dir=str(output_dir),
            include_config_files=False,
            max_debate_rounds=2,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=1))
        result = await run_review(cfg, backend=backend)
        assert result.final_markdown_path.is_file()

    @pytest.mark.asyncio
    async def test_invalid_config_raises(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(code_paths=(), output_dir=str(tmp_repo / "out"))
        with pytest.raises(ValueError, match="Invalid ReviewConfig"):
            await run_review(cfg, backend=MockBackend())

    @pytest.mark.asyncio
    async def test_no_roadmap_still_works(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            roadmap_path=None,
            output_dir=str(output_dir),
            max_debate_rounds=2,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=1))
        result = await run_review(cfg, backend=backend)
        assert result.final_markdown_path.is_file()

    @pytest.mark.asyncio
    async def test_default_mock_backend(self, tmp_repo: Path) -> None:
        """When no backend is passed, MockBackend is used."""
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(tmp_repo / "out"),
            max_debate_rounds=1,
        )
        result = await run_review(cfg)
        assert result.final_markdown_path.is_file()


class TestOutputDirectoryStructure:
    @pytest.mark.asyncio
    async def test_creates_subdirectories(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "llm_reviews"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=2,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=1))
        await run_review(cfg, backend=backend)

        assert (output_dir / "reviewer_a").is_dir()
        assert (output_dir / "reviewer_b").is_dir()
        assert (output_dir / "debate_logs").is_dir()
        assert (output_dir / "final").is_dir()

    @pytest.mark.asyncio
    async def test_output_dir_created_if_missing(self, tmp_repo: Path) -> None:
        output_dir = tmp_repo / "deeply" / "nested" / "output"
        cfg = ReviewConfig(
            code_paths=(str(tmp_repo),),
            output_dir=str(output_dir),
            max_debate_rounds=2,
        )
        backend = MockBackend(responder=converging_responder(converge_on_round=1))
        await run_review(cfg, backend=backend)

        assert output_dir.is_dir()
