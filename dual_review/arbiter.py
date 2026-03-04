"""Arbiter: synthesises the debate into canonical markdown + JSON outputs.

With the Agent SDK backend, the arbiter can use structured output
(``output_format`` with ``json_schema``) to get validated JSON directly.
The markdown document is generated separately via a reasoning call.
"""

from __future__ import annotations

import json
import re
from typing import Any

from dual_review.backend import ReviewBackend
from dual_review.prompts import ARBITER_SYSTEM, ARBITER_PROMPT, ARBITER_MARKDOWN_PROMPT
from dual_review.schemas import ARBITER_OUTPUT_SCHEMA

# Delimiters for legacy parsing (used by MockBackend / fallback).
_JSON_START = "===JSON_START==="
_JSON_END = "===JSON_END==="

# Top-level keys we require in the JSON output.
REQUIRED_JSON_KEYS: frozenset[str] = frozenset(
    {
        "metadata",
        "product_context",
        "system_architecture",
        "data_model",
        "ai_pipeline",
        "roadmap_alignment",
        "documentation_gaps",
        "recommended_fixes",
        "open_questions",
    }
)


async def run_arbiter(
    backend: ReviewBackend,
    model: str,
    reviewer_a_output: str,
    reviewer_b_output: str,
    debate_log: str,
    roadmap_context: str,
) -> tuple[str, dict[str, Any]]:
    """Run the arbiter and return ``(markdown, json_dict)``.

    Uses two backend calls:
    1. ``run_structured`` — produces the validated JSON data.
    2. ``run_reasoning`` — produces the human-readable markdown document.
    """
    context = {
        "roadmap_context": roadmap_context or "(No roadmap provided.)",
        "reviewer_a_output": reviewer_a_output,
        "reviewer_b_output": reviewer_b_output,
        "debate_log": debate_log,
    }

    # Get structured JSON via the backend.
    json_prompt = ARBITER_PROMPT.format_map(context)
    json_dict = await backend.run_structured(
        system_prompt=ARBITER_SYSTEM,
        user_prompt=json_prompt,
        model=model,
        output_schema=ARBITER_OUTPUT_SCHEMA,
    )

    # Validate required keys.
    _validate_json(json_dict)

    # Get markdown document via reasoning.
    md_prompt = ARBITER_MARKDOWN_PROMPT.format_map(context)
    markdown = await backend.run_reasoning(
        system_prompt=ARBITER_SYSTEM,
        user_prompt=md_prompt,
        model=model,
    )

    return markdown, json_dict


class ArbiterParsingError(Exception):
    """Raised when the arbiter output cannot be parsed."""


def parse_arbiter_response(raw: str) -> tuple[str, dict[str, Any]]:
    """Split a raw arbiter response into ``(markdown_text, json_dict)``.

    Legacy parser for responses using ``===JSON_START===`` / ``===JSON_END===``
    delimiters.  Still used by tests with MockBackend.

    Returns
    -------
    tuple[str, dict]
        ``(markdown, parsed_json)``

    Raises
    ------
    ArbiterParsingError
        On missing delimiters, invalid JSON, or missing required keys.
    """
    start_idx = raw.find(_JSON_START)
    end_idx = raw.find(_JSON_END)

    if start_idx == -1:
        raise ArbiterParsingError(f"Missing {_JSON_START!r} delimiter in arbiter output.")
    if end_idx == -1:
        raise ArbiterParsingError(f"Missing {_JSON_END!r} delimiter in arbiter output.")
    if end_idx <= start_idx:
        raise ArbiterParsingError("JSON_END appears before JSON_START.")

    markdown = raw[:start_idx].rstrip()
    json_str = raw[start_idx + len(_JSON_START) : end_idx].strip()

    try:
        parsed: dict[str, Any] = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ArbiterParsingError(f"Invalid JSON in arbiter output: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ArbiterParsingError("Arbiter JSON must be an object at the top level.")

    _validate_json(parsed)
    return markdown, parsed


def _validate_json(data: dict[str, Any]) -> None:
    """Validate that all required keys are present."""
    if not isinstance(data, dict):
        raise ArbiterParsingError("Arbiter JSON must be an object at the top level.")
    missing = REQUIRED_JSON_KEYS - set(data.keys())
    if missing:
        raise ArbiterParsingError(f"Arbiter JSON is missing required keys: {sorted(missing)}")
