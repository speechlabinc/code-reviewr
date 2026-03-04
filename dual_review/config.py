"""Configuration objects for dual_review."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Sequence


# File extensions to scan by default.
DEFAULT_CODE_EXTENSIONS: frozenset[str] = frozenset(
    {".ts", ".tsx", ".js", ".jsx"}
)
DEFAULT_CONFIG_EXTENSIONS: frozenset[str] = frozenset(
    {".json", ".yml", ".yaml"}
)


@dataclasses.dataclass(frozen=True)
class ReviewConfig:
    """Immutable configuration for a dual-LLM review run.

    Parameters
    ----------
    code_paths:
        One or more filesystem paths (files or directories) containing the
        codebase to review.  Relative paths are resolved against *cwd*.
    roadmap_path:
        Path to the product roadmap / context document.  May be ``None`` if no
        roadmap is available (the reviewers will still run, but roadmap-alignment
        analysis will be limited).
    output_dir:
        Where to write all review artefacts.  Created automatically.
    reviewer_a_model:
        Model identifier for Reviewer A.
    reviewer_b_model:
        Model identifier for Reviewer B.
    arbiter_model:
        Model identifier for the Arbiter / synthesiser.
    max_debate_rounds:
        Upper bound on the number of debate turns between the reviewers.
    include_config_files:
        Whether to include ``*.json / *.yml / *.yaml`` files in the scan.
    code_extensions:
        Additional code file extensions to include beyond the defaults.
    max_file_size_bytes:
        Files larger than this are skipped during scanning.
    """

    code_paths: Sequence[str] = (".",)
    roadmap_path: str | None = None
    output_dir: str = "./llm_reviews"

    # Model identifiers (strings; the backend interprets them).
    reviewer_a_model: str = "claude-opus-4-6"
    reviewer_b_model: str = "gpt-4o"
    arbiter_model: str = "claude-opus-4-6"

    # Azure OpenAI settings (used when CompositeBackend routes to Azure).
    azure_endpoint: str | None = None
    azure_api_key: str | None = None
    azure_api_version: str = "2024-12-01-preview"
    azure_deployment_map: tuple[tuple[str, str], ...] = ()  # ((model, deployment), ...)

    # Debate settings.
    max_debate_rounds: int = 5

    # Scanning settings.
    include_config_files: bool = True
    code_extensions: frozenset[str] = DEFAULT_CODE_EXTENSIONS
    max_file_size_bytes: int = 512_000  # 500 KB

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    @property
    def all_extensions(self) -> frozenset[str]:
        """Return the union of code + config extensions (if enabled)."""
        exts = set(self.code_extensions)
        if self.include_config_files:
            exts |= DEFAULT_CONFIG_EXTENSIONS
        return frozenset(exts)

    def resolved_output_dir(self) -> Path:
        return Path(self.output_dir).resolve()

    def validate(self) -> list[str]:
        """Return a list of validation error strings (empty = valid)."""
        errors: list[str] = []
        if not self.code_paths:
            errors.append("code_paths must not be empty.")
        if self.max_debate_rounds < 1:
            errors.append("max_debate_rounds must be >= 1.")
        if self.max_file_size_bytes < 1:
            errors.append("max_file_size_bytes must be >= 1.")
        return errors
