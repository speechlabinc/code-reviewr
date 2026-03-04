"""Example: demonstrate convergence vs max-rounds termination.

Run from the repo root::

    python3.13 examples/custom_convergence.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dual_review import MockBackend, ReviewConfig, run_review


def never_converge_responder(method: str, system_prompt: str, user_prompt: str) -> Any:
    """Responder that never signals convergence."""
    if method == "run_structured":
        return {
            "metadata": {"timestamp": "2026-03-03", "codebase_id": "demo", "reviewer_models": []},
            "product_context": "N/A",
            "system_architecture": {"summary": "Unknown."},
            "data_model": {"summary": "Unknown."},
            "ai_pipeline": {"summary": "Unknown."},
            "roadmap_alignment": {"summary": "Unknown."},
            "documentation_gaps": [],
            "recommended_fixes": [],
            "open_questions": ["Everything is unresolved."],
        }
    if method == "run_reasoning" and "arbiter" in system_prompt.lower():
        return "# Inconclusive Review\n\nReviewers could not converge."
    return "I still disagree. More analysis needed."


async def main() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        (root / "app.ts").write_text("export default {};")

        config = ReviewConfig(
            code_paths=(str(root),),
            output_dir=str(root / "reviews"),
            max_debate_rounds=3,
            include_config_files=False,
        )

        print("=== Scenario: debate never converges ===")
        backend = MockBackend(responder=never_converge_responder)
        result = await run_review(config, backend=backend)
        print(result.summary())
        print()

        log_text = result.debate_log_path.read_text()
        print(f"Debate log length: {len(log_text)} chars")
        print(f"Contains 'Round 3': {'Round 3' in log_text}")


if __name__ == "__main__":
    asyncio.run(main())
