"""Example: basic programmatic usage with MockBackend.

Run from the repo root::

    python3.13 examples/basic_usage.py
"""

from __future__ import annotations

import asyncio
import sys
import textwrap
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dual_review import MockBackend, ReviewConfig, run_review


def demo_responder(method: str, system_prompt: str, user_prompt: str) -> Any:
    """A demo responder that returns plausible canned responses."""
    if method == "run_structured":
        return {
            "metadata": {"timestamp": "2026-03-03", "codebase_id": "demo", "reviewer_models": ["demo-a", "demo-b"]},
            "product_context": "Demo product.",
            "system_architecture": {"summary": "Express + React."},
            "data_model": {"summary": "SQLite."},
            "ai_pipeline": {"summary": "None yet."},
            "roadmap_alignment": {"summary": "MVP aligned."},
            "documentation_gaps": ["Everything"],
            "recommended_fixes": [{"area": "Docs", "recommendation": "Write them."}],
            "open_questions": ["Which production DB?"],
        }
    if method == "run_reasoning" and "arbiter" in system_prompt.lower():
        return "# Demo Review\n\n## 1. Context\nDemo.\n\n## 2. System Architecture\nExpress + React."
    if method == "run_reasoning":
        return textwrap.dedent("""\
            I agree.

            ## AGREED ARCHITECTURE & DATA MODEL
            Express + React, SQLite storage.

            ## AGREED LLM/ML PIPELINE
            No pipeline; needs to be built.

            ## CONVERGENCE STATEMENT
            We have converged on the final set of architecture and design-level issues.
        """)
    return "### 1. System Architecture (Current)\nSimple Express.js server."


async def main() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        src = root / "src"
        src.mkdir()
        (src / "index.ts").write_text("console.log('hello');")
        (root / "package.json").write_text('{"name":"demo"}')

        config = ReviewConfig(
            code_paths=(str(root),),
            output_dir=str(root / "llm_reviews"),
            max_debate_rounds=3,
        )

        backend = MockBackend(responder=demo_responder)
        result = await run_review(config, backend=backend)

        print(result.summary())
        print()
        print("Final JSON content:")
        print(result.final_json_path.read_text()[:500])


if __name__ == "__main__":
    asyncio.run(main())
