"""Filesystem scanner for codebase files.

Walks the given code paths and collects files matching the configured
extensions, skipping oversized files and common non-source directories.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Sequence

from dual_review.config import ReviewConfig

# Directories we never descend into.
_SKIP_DIRS: frozenset[str] = frozenset(
    {
        "node_modules",
        ".git",
        ".next",
        "dist",
        "build",
        ".turbo",
        "__pycache__",
        ".pytest_cache",
        "coverage",
    }
)


@dataclasses.dataclass(frozen=True)
class ScannedFile:
    """A file discovered by the scanner, with its content loaded."""

    path: Path
    relative_path: str
    content: str
    size_bytes: int


def scan_codebase(config: ReviewConfig) -> list[ScannedFile]:
    """Return a sorted list of :class:`ScannedFile` objects for the codebase.

    Files are sorted by relative path for determinism.
    """
    exts = config.all_extensions
    results: list[ScannedFile] = []

    for code_path_str in config.code_paths:
        root = Path(code_path_str).resolve()
        if root.is_file():
            _maybe_add_file(root, root.parent, exts, config.max_file_size_bytes, results)
        elif root.is_dir():
            _walk(root, root, exts, config.max_file_size_bytes, results)

    results.sort(key=lambda sf: sf.relative_path)
    return results


def load_roadmap(config: ReviewConfig) -> str | None:
    """Load the product roadmap text, or ``None`` if not configured / missing."""
    if config.roadmap_path is None:
        return None
    p = Path(config.roadmap_path).resolve()
    if not p.is_file():
        return None
    return p.read_text(encoding="utf-8", errors="replace")


# ------------------------------------------------------------------ #
# Internal helpers
# ------------------------------------------------------------------ #


def _walk(
    directory: Path,
    root: Path,
    exts: frozenset[str],
    max_size: int,
    out: list[ScannedFile],
) -> None:
    try:
        entries = sorted(directory.iterdir())
    except PermissionError:
        return
    for entry in entries:
        if entry.is_dir():
            if entry.name not in _SKIP_DIRS:
                _walk(entry, root, exts, max_size, out)
        elif entry.is_file():
            _maybe_add_file(entry, root, exts, max_size, out)


def _maybe_add_file(
    path: Path,
    root: Path,
    exts: frozenset[str],
    max_size: int,
    out: list[ScannedFile],
) -> None:
    if path.suffix not in exts:
        return
    try:
        size = path.stat().st_size
    except OSError:
        return
    if size > max_size:
        return
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    out.append(
        ScannedFile(
            path=path,
            relative_path=str(path.relative_to(root)),
            content=content,
            size_bytes=size,
        )
    )
