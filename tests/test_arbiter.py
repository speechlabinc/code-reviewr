"""Tests for arbiter output parsing."""

from __future__ import annotations

import json

import pytest

from dual_review.arbiter import (
    REQUIRED_JSON_KEYS,
    ArbiterParsingError,
    parse_arbiter_response,
)


def _make_valid_json() -> str:
    """Return a JSON string with all required keys."""
    return json.dumps(
        {
            "metadata": {"timestamp": "2026-03-03T00:00:00Z", "codebase_id": "test", "reviewer_models": []},
            "product_context": "Context.",
            "system_architecture": {"summary": "Mono."},
            "data_model": {"summary": "PG."},
            "ai_pipeline": {"summary": "OpenAI."},
            "roadmap_alignment": {"summary": "OK."},
            "documentation_gaps": ["None"],
            "recommended_fixes": [{"area": "Arch", "recommendation": "Split."}],
            "open_questions": ["What about caching?"],
        },
        indent=2,
    )


class TestParseArbiterResponse:
    def test_valid_response_splits_correctly(self) -> None:
        json_str = _make_valid_json()
        raw = f"# Some markdown\n\nContent here.\n\n===JSON_START===\n{json_str}\n===JSON_END===\n"
        md, data = parse_arbiter_response(raw)
        assert "# Some markdown" in md
        assert "Content here." in md
        assert isinstance(data, dict)
        for key in REQUIRED_JSON_KEYS:
            assert key in data

    def test_missing_json_start(self) -> None:
        raw = f"# Markdown\n===JSON_END===\n"
        with pytest.raises(ArbiterParsingError, match="JSON_START"):
            parse_arbiter_response(raw)

    def test_missing_json_end(self) -> None:
        raw = f"# Markdown\n===JSON_START===\n{{}}\n"
        with pytest.raises(ArbiterParsingError, match="JSON_END"):
            parse_arbiter_response(raw)

    def test_invalid_json(self) -> None:
        raw = "Markdown\n===JSON_START===\n{not valid json\n===JSON_END===\n"
        with pytest.raises(ArbiterParsingError, match="Invalid JSON"):
            parse_arbiter_response(raw)

    def test_json_not_an_object(self) -> None:
        raw = 'Markdown\n===JSON_START===\n["a list"]\n===JSON_END===\n'
        with pytest.raises(ArbiterParsingError, match="object"):
            parse_arbiter_response(raw)

    def test_missing_required_keys(self) -> None:
        partial = json.dumps({"metadata": {}, "product_context": "x"})
        raw = f"Markdown\n===JSON_START===\n{partial}\n===JSON_END===\n"
        with pytest.raises(ArbiterParsingError, match="missing required keys"):
            parse_arbiter_response(raw)

    def test_markdown_is_trimmed(self) -> None:
        json_str = _make_valid_json()
        raw = f"  \n# Title\n  \n===JSON_START===\n{json_str}\n===JSON_END===\n"
        md, _ = parse_arbiter_response(raw)
        # Trailing whitespace before the JSON delimiter should be stripped.
        assert not md.endswith("\n\n\n")

    def test_all_required_keys_present_in_constant(self) -> None:
        expected = {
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
        assert REQUIRED_JSON_KEYS == expected

    def test_json_end_before_json_start(self) -> None:
        raw = "===JSON_END===\n===JSON_START===\n{}\n"
        with pytest.raises(ArbiterParsingError):
            parse_arbiter_response(raw)
