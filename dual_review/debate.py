"""Debate orchestration between two reviewers.

Runs a multi-turn debate where each reviewer can see:
- The product context.
- Their own initial review.
- The other reviewer's initial review.
- The full debate history so far.

Terminates on convergence or when max rounds are exhausted.

With the Agent SDK backend, debate turns use pure reasoning (no tools)
since the reviewers have already explored the codebase during initial review.
"""

from __future__ import annotations

import dataclasses
from typing import Sequence

from dual_review.backend import ReviewBackend
from dual_review.prompts import DEBATE_SYSTEM, DEBATE_TURN_PROMPT

# Markers we look for in a reviewer's response to detect convergence.
_CONVERGENCE_MARKERS: Sequence[str] = (
    "## AGREED ARCHITECTURE & DATA MODEL",
    "## AGREED LLM/ML PIPELINE",
    "## CONVERGENCE STATEMENT",
)


@dataclasses.dataclass
class DebateResult:
    """Outcome of the debate phase."""

    converged: bool
    rounds_completed: int
    termination_reason: str  # "converged" | "max_rounds"
    log: str  # The full debate log (markdown)


def detect_convergence(response_text: str) -> bool:
    """Return ``True`` if *response_text* contains all convergence markers."""
    upper = response_text.upper()
    return all(marker.upper() in upper for marker in _CONVERGENCE_MARKERS)


async def run_debate(
    backend: ReviewBackend,
    model_a: str,
    model_b: str,
    review_a: str,
    review_b: str,
    roadmap_context: str,
    max_rounds: int,
) -> DebateResult:
    """Execute the multi-turn debate between two reviewers.

    Each "round" consists of one turn by Reviewer A followed by one turn by
    Reviewer B.  We check for convergence after *each* individual turn.

    Parameters
    ----------
    backend:
        The review backend.
    model_a / model_b:
        Model identifiers for each reviewer.
    review_a / review_b:
        The initial review text from each reviewer.
    roadmap_context:
        Product roadmap text.
    max_rounds:
        Maximum number of rounds.

    Returns
    -------
    DebateResult
    """
    debate_entries: list[str] = []
    roadmap = roadmap_context or "(No roadmap provided.)"

    for round_num in range(1, max_rounds + 1):
        history_text = "\n\n".join(debate_entries) if debate_entries else "(No debate history yet.)"

        # --- Reviewer A turn ---
        turn_a = await _debate_turn(
            backend,
            model_a,
            roadmap,
            own_review=review_a,
            other_review=review_b,
            debate_history=history_text,
        )
        entry_a = f"### Round {round_num} — Reviewer A\n\n{turn_a}"
        debate_entries.append(entry_a)

        if detect_convergence(turn_a):
            return DebateResult(
                converged=True,
                rounds_completed=round_num,
                termination_reason="converged",
                log="\n\n".join(debate_entries),
            )

        # Update history for B's turn.
        history_text = "\n\n".join(debate_entries)

        # --- Reviewer B turn ---
        turn_b = await _debate_turn(
            backend,
            model_b,
            roadmap,
            own_review=review_b,
            other_review=review_a,
            debate_history=history_text,
        )
        entry_b = f"### Round {round_num} — Reviewer B\n\n{turn_b}"
        debate_entries.append(entry_b)

        if detect_convergence(turn_b):
            return DebateResult(
                converged=True,
                rounds_completed=round_num,
                termination_reason="converged",
                log="\n\n".join(debate_entries),
            )

    # Exhausted all rounds without convergence.
    return DebateResult(
        converged=False,
        rounds_completed=max_rounds,
        termination_reason="max_rounds",
        log="\n\n".join(debate_entries),
    )


# ------------------------------------------------------------------ #
# Internal helpers
# ------------------------------------------------------------------ #


async def _debate_turn(
    backend: ReviewBackend,
    model: str,
    roadmap: str,
    own_review: str,
    other_review: str,
    debate_history: str,
) -> str:
    user_prompt = DEBATE_TURN_PROMPT.format_map(
        {
            "roadmap_context": roadmap,
            "own_review": own_review,
            "other_review": other_review,
            "debate_history": debate_history,
        }
    )
    return await backend.run_reasoning(
        system_prompt=DEBATE_SYSTEM,
        user_prompt=user_prompt,
        model=model,
    )
