"""Main orchestrator: wires together scanning, reviews, debate, and arbiter.

This module exposes :func:`run_review`, the single programmatic entry point
for the entire dual-LLM review pipeline.  The pipeline is fully async to
support the Agent SDK's async API.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dual_review.arbiter import run_arbiter
from dual_review.backend import MockBackend, ReviewBackend
from dual_review.config import ReviewConfig
from dual_review.debate import DebateResult, run_debate
from dual_review.result import ReviewResult
from dual_review.reviewer import run_initial_review
from dual_review.scanner import ScannedFile, load_roadmap, scan_codebase


async def run_review(
    config: ReviewConfig,
    backend: ReviewBackend | None = None,
) -> ReviewResult:
    """Execute the full dual-LLM review pipeline.

    Parameters
    ----------
    config:
        Review configuration.
    backend:
        The review backend to use.  If ``None``, a :class:`MockBackend` is
        used (useful for testing without real LLM calls).

    Returns
    -------
    ReviewResult
        Structured result including convergence status and all output paths.
    """
    if backend is None:
        backend = MockBackend()

    # Validate config.
    errors = config.validate()
    if errors:
        raise ValueError(f"Invalid ReviewConfig: {'; '.join(errors)}")

    # ---- Set up output directories ---- #
    out = config.resolved_output_dir()
    reviewer_a_dir = out / "reviewer_a"
    reviewer_b_dir = out / "reviewer_b"
    debate_dir = out / "debate_logs"
    final_dir = out / "final"

    for d in (reviewer_a_dir, reviewer_b_dir, debate_dir, final_dir):
        d.mkdir(parents=True, exist_ok=True)

    # ---- Scan codebase (synchronous — filesystem only) ---- #
    files = scan_codebase(config)
    codebase_summary = _build_codebase_summary(files)
    roadmap = load_roadmap(config) or ""

    # Determine the cwd for tool-using agents (first code path).
    cwd = str(Path(config.code_paths[0]).resolve())

    # ---- Phase 1: independent reviews (can run in parallel) ---- #
    review_a, review_b = await asyncio.gather(
        run_initial_review(backend, config.reviewer_a_model, codebase_summary, roadmap, cwd),
        run_initial_review(backend, config.reviewer_b_model, codebase_summary, roadmap, cwd),
    )

    _write(reviewer_a_dir / "initial_review.md", review_a)
    _write(reviewer_b_dir / "initial_review.md", review_b)

    # ---- Phase 2: debate ---- #
    debate_result: DebateResult = await run_debate(
        backend=backend,
        model_a=config.reviewer_a_model,
        model_b=config.reviewer_b_model,
        review_a=review_a,
        review_b=review_b,
        roadmap_context=roadmap,
        max_rounds=config.max_debate_rounds,
    )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    debate_log_path = debate_dir / f"debate_{ts}.md"
    _write(debate_log_path, debate_result.log)

    # ---- Phase 3: arbiter synthesis ---- #
    markdown, json_dict = await run_arbiter(
        backend=backend,
        model=config.arbiter_model,
        reviewer_a_output=review_a,
        reviewer_b_output=review_b,
        debate_log=debate_result.log,
        roadmap_context=roadmap,
    )

    md_path = final_dir / "architecture_and_pipeline_review.md"
    json_path = final_dir / "architecture_and_pipeline_review.json"

    _write(md_path, markdown)
    _write(json_path, json.dumps(json_dict, indent=2, ensure_ascii=False))

    return ReviewResult(
        converged=debate_result.converged,
        termination_reason=debate_result.termination_reason,
        debate_rounds_completed=debate_result.rounds_completed,
        reviewer_a_dir=reviewer_a_dir,
        reviewer_b_dir=reviewer_b_dir,
        debate_log_path=debate_log_path,
        final_markdown_path=md_path,
        final_json_path=json_path,
    )


def run_review_sync(
    config: ReviewConfig,
    backend: ReviewBackend | None = None,
) -> ReviewResult:
    """Synchronous wrapper around :func:`run_review`.

    Convenience for scripts and CLI usage.
    """
    return asyncio.run(run_review(config, backend))


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #


def _build_codebase_summary(files: list[ScannedFile]) -> str:
    """Build a single string summarising the scanned files.

    This serves as initial orientation for the reviewer agents.  With the
    Agent SDK, reviewers can then use Read/Grep/Glob to explore further.
    """
    if not files:
        return "(No matching source files found.)"

    parts: list[str] = [f"Found {len(files)} files:\n"]
    for sf in files:
        # Include a brief preview rather than full content, since the agent
        # can Read files on its own.
        preview = sf.content[:200].replace("\n", " ")
        parts.append(f"- {sf.relative_path} ({sf.size_bytes} bytes): {preview}…")
    return "\n".join(parts)


def _write(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
