"""
dual_review - A dual-LLM architecture review library.

Orchestrates two independent LLM reviewers (powered by the Claude Agent SDK)
+ an arbiter to produce canonical architecture, data-model, and AI-pipeline
reviews of a Node/TypeScript codebase aligned against a product roadmap.

Reviewer agents actively browse the codebase using Read/Grep/Glob tools,
then debate their findings before an arbiter synthesises the final report.

Quick start (programmatic)::

    import asyncio
    from dual_review import ReviewConfig, run_review
    from dual_review.backend import AgentSDKBackend

    result = asyncio.run(run_review(
        ReviewConfig(
            code_paths=["./src"],
            roadmap_path="./docs/product_roadmap.md",
            output_dir="./llm_reviews",
        ),
        backend=AgentSDKBackend(),
    ))
    print(result.summary())

Quick start (CLI)::

    python -m dual_review --code-paths . --roadmap ./docs/product_roadmap.md

"""

from dual_review.config import ReviewConfig
from dual_review.orchestrator import run_review, run_review_sync
from dual_review.result import ReviewResult
from dual_review.backend import (
    ReviewBackend,
    AgentSDKBackend,
    AzureOpenAIBackend,
    CompositeBackend,
    MockBackend,
)

__all__ = [
    "ReviewConfig",
    "run_review",
    "run_review_sync",
    "ReviewResult",
    "ReviewBackend",
    "AgentSDKBackend",
    "AzureOpenAIBackend",
    "CompositeBackend",
    "MockBackend",
]

__version__ = "0.3.0"
