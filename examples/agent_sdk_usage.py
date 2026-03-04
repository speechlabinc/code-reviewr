"""Example: using the real Agent SDK backend.

This example shows how to run the review with the actual Claude Agent SDK.
Requires ANTHROPIC_API_KEY to be set in the environment.

Run from the repo root::

    ANTHROPIC_API_KEY=sk-... python3.13 examples/agent_sdk_usage.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dual_review import AgentSDKBackend, ReviewConfig, run_review


async def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY to use the Agent SDK backend.")
        print("Example: ANTHROPIC_API_KEY=sk-... python3.13 examples/agent_sdk_usage.py")
        sys.exit(1)

    # Point at the repo you want to review.
    repo_path = os.environ.get("REVIEW_REPO_PATH", ".")

    config = ReviewConfig(
        code_paths=(repo_path,),
        roadmap_path=os.environ.get("ROADMAP_PATH"),
        output_dir="./llm_reviews",
        reviewer_a_model="claude-opus-4-6",
        reviewer_b_model="claude-opus-4-6",
        arbiter_model="claude-opus-4-6",
        max_debate_rounds=3,
    )

    print("Starting review with Agent SDK…")
    print(f"  Repo:     {repo_path}")
    print(f"  Roadmap:  {config.roadmap_path or '(none)'}")
    print()

    backend = AgentSDKBackend()
    result = await run_review(config, backend=backend)

    print(result.summary())
    print()
    print(f"Open the markdown report: {result.final_markdown_path}")


if __name__ == "__main__":
    asyncio.run(main())
