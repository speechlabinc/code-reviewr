"""Tests for the CLI argument parser and backend builder."""

from __future__ import annotations

import pytest

from dual_review.__main__ import _parse_deployment_map, build_parser


class TestCLIParser:
    def test_defaults(self) -> None:
        parser = build_parser()
        args = parser.parse_args([])
        assert args.code_paths == ["."]
        assert args.roadmap is None
        assert args.output_dir == "./llm_reviews"
        assert args.max_debate_rounds == 5
        assert args.no_config_files is False
        assert args.reviewer_b_model == "gpt-4o"
        assert args.azure_endpoint is None
        assert args.azure_deployments == []

    def test_custom_paths(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["--code-paths", "./src", "./lib"])
        assert args.code_paths == ["./src", "./lib"]

    def test_all_options(self) -> None:
        parser = build_parser()
        args = parser.parse_args([
            "--code-paths", "./a",
            "--roadmap", "./road.md",
            "--output-dir", "/tmp/out",
            "--reviewer-a-model", "m-a",
            "--reviewer-b-model", "gpt-4o",
            "--arbiter-model", "m-c",
            "--max-debate-rounds", "10",
            "--no-config-files",
        ])
        assert args.roadmap == "./road.md"
        assert args.output_dir == "/tmp/out"
        assert args.reviewer_a_model == "m-a"
        assert args.reviewer_b_model == "gpt-4o"
        assert args.arbiter_model == "m-c"
        assert args.max_debate_rounds == 10
        assert args.no_config_files is True

    def test_azure_endpoint_option(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["--azure-endpoint", "https://my.openai.azure.com/"])
        assert args.azure_endpoint == "https://my.openai.azure.com/"

    def test_azure_deployment_option_single(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["--azure-deployment", "gpt-4o=my-deploy"])
        assert args.azure_deployments == ["gpt-4o=my-deploy"]

    def test_azure_deployment_option_multiple(self) -> None:
        parser = build_parser()
        args = parser.parse_args([
            "--azure-deployment", "gpt-4o=deploy-a",
            "--azure-deployment", "gpt-4o-mini=deploy-b",
        ])
        assert args.azure_deployments == ["gpt-4o=deploy-a", "gpt-4o-mini=deploy-b"]

    def test_mock_flag(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["--mock"])
        assert args.mock is True


class TestParseDeploymentMap:
    def test_single_entry(self) -> None:
        result = _parse_deployment_map(["gpt-4o=my-deployment"])
        assert result == {"gpt-4o": "my-deployment"}

    def test_multiple_entries(self) -> None:
        result = _parse_deployment_map(["gpt-4o=deploy-a", "gpt-4o-mini=deploy-b"])
        assert result == {"gpt-4o": "deploy-a", "gpt-4o-mini": "deploy-b"}

    def test_empty_list(self) -> None:
        assert _parse_deployment_map([]) == {}

    def test_invalid_entry_raises(self) -> None:
        with pytest.raises(ValueError, match="MODEL=DEPLOYMENT"):
            _parse_deployment_map(["gpt-4o-no-equals"])

    def test_deployment_name_can_contain_equals(self) -> None:
        # Only the first '=' is used as separator.
        result = _parse_deployment_map(["gpt-4o=deploy=name"])
        assert result == {"gpt-4o": "deploy=name"}
