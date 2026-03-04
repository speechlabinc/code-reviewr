"""Structured result object returned by :func:`run_review`."""

from __future__ import annotations

import dataclasses
from pathlib import Path


@dataclasses.dataclass
class ReviewResult:
    """Captures every artefact and status produced by a review run.

    All path fields are *absolute* :class:`~pathlib.Path` objects so callers
    can inspect them without guessing relative bases.
    """

    converged: bool
    termination_reason: str  # "converged" | "max_rounds"
    debate_rounds_completed: int

    reviewer_a_dir: Path
    reviewer_b_dir: Path
    debate_log_path: Path
    final_markdown_path: Path
    final_json_path: Path

    def summary(self) -> str:
        """Return a human-readable multi-line summary."""
        lines = [
            "=== Dual-LLM Architecture Review ===",
            f"Converged:            {self.converged}",
            f"Termination reason:   {self.termination_reason}",
            f"Debate rounds:        {self.debate_rounds_completed}",
            "",
            "Output paths:",
            f"  Reviewer A:         {self.reviewer_a_dir}",
            f"  Reviewer B:         {self.reviewer_b_dir}",
            f"  Debate log:         {self.debate_log_path}",
            f"  Final markdown:     {self.final_markdown_path}",
            f"  Final JSON:         {self.final_json_path}",
        ]
        return "\n".join(lines)
