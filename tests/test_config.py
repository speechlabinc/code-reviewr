"""Tests for ReviewConfig creation and validation."""

from __future__ import annotations

from dual_review.config import (
    DEFAULT_CODE_EXTENSIONS,
    DEFAULT_CONFIG_EXTENSIONS,
    ReviewConfig,
)


class TestReviewConfigDefaults:
    def test_default_code_paths(self) -> None:
        cfg = ReviewConfig()
        assert cfg.code_paths == (".",)

    def test_default_models(self) -> None:
        cfg = ReviewConfig()
        assert cfg.reviewer_a_model == "claude-opus-4-6"
        assert cfg.reviewer_b_model == "gpt-4o"
        assert cfg.arbiter_model == "claude-opus-4-6"

    def test_default_debate_rounds(self) -> None:
        cfg = ReviewConfig()
        assert cfg.max_debate_rounds == 5

    def test_default_extensions_include_config(self) -> None:
        cfg = ReviewConfig(include_config_files=True)
        assert cfg.all_extensions == DEFAULT_CODE_EXTENSIONS | DEFAULT_CONFIG_EXTENSIONS

    def test_extensions_without_config(self) -> None:
        cfg = ReviewConfig(include_config_files=False)
        assert cfg.all_extensions == DEFAULT_CODE_EXTENSIONS

    def test_frozen_prevents_mutation(self) -> None:
        cfg = ReviewConfig()
        try:
            cfg.max_debate_rounds = 99  # type: ignore[misc]
            raised = False
        except (AttributeError, TypeError, dataclasses.FrozenInstanceError):
            raised = True
        assert raised, "ReviewConfig should be frozen / immutable."


class TestReviewConfigValidation:
    def test_valid_config_has_no_errors(self) -> None:
        cfg = ReviewConfig()
        assert cfg.validate() == []

    def test_empty_code_paths(self) -> None:
        cfg = ReviewConfig(code_paths=())
        errors = cfg.validate()
        assert any("code_paths" in e for e in errors)

    def test_zero_debate_rounds(self) -> None:
        cfg = ReviewConfig(max_debate_rounds=0)
        errors = cfg.validate()
        assert any("max_debate_rounds" in e for e in errors)

    def test_negative_max_file_size(self) -> None:
        cfg = ReviewConfig(max_file_size_bytes=-1)
        errors = cfg.validate()
        assert any("max_file_size_bytes" in e for e in errors)

    def test_custom_values_propagate(self) -> None:
        cfg = ReviewConfig(
            code_paths=("/a", "/b"),
            output_dir="/out",
            reviewer_a_model="model-a",
            reviewer_b_model="model-b",
            arbiter_model="model-c",
            max_debate_rounds=10,
        )
        assert cfg.code_paths == ("/a", "/b")
        assert cfg.output_dir == "/out"
        assert cfg.reviewer_a_model == "model-a"
        assert cfg.max_debate_rounds == 10


# Need this for the frozen test.
import dataclasses
