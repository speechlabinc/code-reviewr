"""Tests for the filesystem scanner."""

from __future__ import annotations

from pathlib import Path

from dual_review.config import ReviewConfig
from dual_review.scanner import ScannedFile, load_roadmap, scan_codebase


class TestScanCodebase:
    def test_finds_ts_files(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(code_paths=(str(tmp_repo),))
        files = scan_codebase(cfg)
        ts_files = [f for f in files if f.path.suffix == ".ts"]
        assert len(ts_files) == 2
        names = {f.path.name for f in ts_files}
        assert names == {"index.ts", "utils.ts"}

    def test_finds_config_files_when_enabled(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(code_paths=(str(tmp_repo),), include_config_files=True)
        files = scan_codebase(cfg)
        json_files = [f for f in files if f.path.suffix == ".json"]
        assert len(json_files) >= 2  # package.json + tsconfig.json

    def test_excludes_config_files_when_disabled(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(code_paths=(str(tmp_repo),), include_config_files=False)
        files = scan_codebase(cfg)
        json_files = [f for f in files if f.path.suffix == ".json"]
        assert len(json_files) == 0

    def test_empty_repo_returns_empty_list(self, empty_repo: Path) -> None:
        cfg = ReviewConfig(code_paths=(str(empty_repo),), include_config_files=False)
        files = scan_codebase(cfg)
        assert files == []

    def test_skips_node_modules(self, tmp_repo: Path) -> None:
        nm = tmp_repo / "node_modules" / "some-pkg"
        nm.mkdir(parents=True)
        (nm / "index.js").write_text("module.exports = {};")

        cfg = ReviewConfig(code_paths=(str(tmp_repo),))
        files = scan_codebase(cfg)
        assert all("node_modules" not in f.relative_path for f in files)

    def test_skips_oversized_files(self, tmp_repo: Path) -> None:
        big = tmp_repo / "src" / "big.ts"
        big.write_text("x" * 1_000_000)

        cfg = ReviewConfig(code_paths=(str(tmp_repo),), max_file_size_bytes=512_000)
        files = scan_codebase(cfg)
        assert all(f.path.name != "big.ts" for f in files)

    def test_results_are_sorted(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(code_paths=(str(tmp_repo),))
        files = scan_codebase(cfg)
        paths = [f.relative_path for f in files]
        assert paths == sorted(paths)

    def test_scanned_file_has_content(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(code_paths=(str(tmp_repo),))
        files = scan_codebase(cfg)
        index = next(f for f in files if f.path.name == "index.ts")
        assert "console.log" in index.content

    def test_single_file_path(self, tmp_repo: Path) -> None:
        single_file = tmp_repo / "src" / "index.ts"
        cfg = ReviewConfig(code_paths=(str(single_file),))
        files = scan_codebase(cfg)
        assert len(files) == 1
        assert files[0].path.name == "index.ts"


class TestLoadRoadmap:
    def test_loads_existing_roadmap(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(roadmap_path=str(tmp_repo / "docs" / "product_roadmap.md"))
        text = load_roadmap(cfg)
        assert text is not None
        assert "Phase 1" in text

    def test_returns_none_when_missing(self, tmp_repo: Path) -> None:
        cfg = ReviewConfig(roadmap_path=str(tmp_repo / "nonexistent.md"))
        assert load_roadmap(cfg) is None

    def test_returns_none_when_not_configured(self) -> None:
        cfg = ReviewConfig(roadmap_path=None)
        assert load_roadmap(cfg) is None
