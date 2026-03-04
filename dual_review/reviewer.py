"""Reviewer: runs the initial independent review phase for one LLM.

With the Agent SDK backend, reviewers are tool-using agents that can
actively browse the codebase using Read/Grep/Glob.  They receive an
initial orientation (file listing + roadmap) and then explore on their own.
"""

from __future__ import annotations

from dual_review.backend import ReviewBackend
from dual_review.prompts import REVIEWER_SYSTEM, REVIEWER_INITIAL_PROMPT


async def run_initial_review(
    backend: ReviewBackend,
    model: str,
    codebase_summary: str,
    roadmap_context: str,
    cwd: str = ".",
) -> str:
    """Execute a single reviewer's initial pass and return the review text.

    The reviewer agent can use filesystem tools (Read, Grep, Glob) to
    explore the codebase beyond what's in the initial summary.

    Parameters
    ----------
    backend:
        The review backend (Agent SDK or mock).
    model:
        Model identifier to use.
    codebase_summary:
        A pre-formatted summary/listing of the scanned codebase (orientation).
    roadmap_context:
        The product roadmap / context text (may be empty string).
    cwd:
        Working directory for the agent (root of the repo being reviewed).

    Returns
    -------
    str
        The full review text produced by the agent.
    """
    user_prompt = REVIEWER_INITIAL_PROMPT.format_map(
        {
            "codebase_summary": codebase_summary,
            "roadmap_context": roadmap_context or "(No roadmap provided.)",
        }
    )
    return await backend.run_tool_agent(
        system_prompt=REVIEWER_SYSTEM,
        user_prompt=user_prompt,
        model=model,
        cwd=cwd,
        tools=["Read", "Grep", "Glob"],
    )
