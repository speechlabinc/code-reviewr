"""Tests for JSON schemas."""

from __future__ import annotations

from dual_review.schemas import ARBITER_OUTPUT_SCHEMA, DEBATE_TURN_SCHEMA


class TestArbiterOutputSchema:
    def test_has_required_keys(self) -> None:
        required = ARBITER_OUTPUT_SCHEMA["required"]
        expected = [
            "metadata",
            "product_context",
            "system_architecture",
            "data_model",
            "ai_pipeline",
            "roadmap_alignment",
            "documentation_gaps",
            "recommended_fixes",
            "open_questions",
        ]
        assert set(required) == set(expected)

    def test_is_object_type(self) -> None:
        assert ARBITER_OUTPUT_SCHEMA["type"] == "object"

    def test_metadata_has_required_fields(self) -> None:
        metadata = ARBITER_OUTPUT_SCHEMA["properties"]["metadata"]
        assert "timestamp" in metadata["properties"]
        assert "codebase_id" in metadata["properties"]
        assert "reviewer_models" in metadata["properties"]


class TestDebateTurnSchema:
    def test_has_required_keys(self) -> None:
        required = DEBATE_TURN_SCHEMA["required"]
        assert "analysis" in required
        assert "converged" in required

    def test_converged_is_boolean(self) -> None:
        converged = DEBATE_TURN_SCHEMA["properties"]["converged"]
        assert converged["type"] == "boolean"
