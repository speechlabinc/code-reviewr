"""Example: Reviewer A = Claude (Anthropic), Reviewer B = Azure OpenAI.

Required environment variables::

    ANTHROPIC_API_KEY=sk-ant-...
    AZURE_OPENAI_ENDPOINT=https://my-resource.openai.azure.com/
    AZURE_OPENAI_API_KEY=...

Run from the repo root::

    python3.13 examples/azure_claude_review.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dual_review import (
    AgentSDKBackend,
    AzureOpenAIBackend,
    CompositeBackend,
    ReviewConfig,
    run_review,
)


async def main() -> None:
    missing = [
        v for v in ("ANTHROPIC_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY")
        if not os.environ.get(v)
    ]
    if missing:
        print(f"Missing environment variables: {', '.join(missing)}")
        print("Set them and re-run this example.")
        sys.exit(1)

    repo_path = os.environ.get("REVIEW_REPO_PATH", ".")

    config = ReviewConfig(
        code_paths=(repo_path,),
        roadmap_path=os.environ.get("ROADMAP_PATH"),
        output_dir="./llm_reviews",
        # Reviewer A uses Claude (tool-using agent, browses the codebase).
        reviewer_a_model="claude-opus-4-6",
        # Reviewer B uses Azure OpenAI (reasoning only — still effective).
        reviewer_b_model="gpt-4o",
        # Arbiter uses Claude for synthesis.
        arbiter_model="claude-opus-4-6",
        max_debate_rounds=3,
        # Pass Azure settings so they can also be used programmatically.
        azure_deployment_map=(("gpt-4o", os.environ.get("AZURE_GPT4O_DEPLOYMENT", "gpt-4o")),),
    )

    # Build composite backend: Claude routes for "claude-*", Azure for "gpt-*".
    azure = AzureOpenAIBackend(
        deployment_map=dict(config.azure_deployment_map),
    )
    claude = AgentSDKBackend()
    backend = CompositeBackend(
        routes={"claude": claude, "gpt": azure},
        default=claude,
    )

    print("=== Dual-LLM Review: Claude + Azure OpenAI ===")
    print(f"Repo:     {repo_path}")
    print(f"Reviewer A: {config.reviewer_a_model}  (Claude Agent SDK — tool-using)")
    print(f"Reviewer B: {config.reviewer_b_model}  (Azure OpenAI — reasoning)")
    print(f"Arbiter:    {config.arbiter_model}")
    print()

    result = await run_review(config, backend=backend)
    print(result.summary())
    print()
    print(f"Open the report: {result.final_markdown_path}")


if __name__ == "__main__":
    asyncio.run(main())
