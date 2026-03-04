"""CLI entry point for dual_review.

Usage::

    # Both reviewers use Claude (Anthropic key):
    python -m dual_review --code-paths ./src --roadmap ./docs/product_roadmap.md

    # Reviewer A = Claude, Reviewer B = Azure OpenAI:
    python -m dual_review \\
        --code-paths ./src \\
        --reviewer-b-model gpt-4o \\
        --azure-endpoint https://my-resource.openai.azure.com/ \\
        --azure-deployment gpt-4o=my-gpt4o-deployment

Run ``python -m dual_review --help`` for all options.
"""

from __future__ import annotations

import argparse
import os
import sys

from dual_review.config import ReviewConfig
from dual_review.orchestrator import run_review_sync


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dual_review",
        description="Dual-LLM architecture review for Node/TypeScript codebases.",
    )
    p.add_argument(
        "--code-paths",
        nargs="+",
        default=["."],
        metavar="PATH",
        help="Paths to include in the review. Default: current dir.",
    )
    p.add_argument(
        "--roadmap",
        default=None,
        metavar="FILE",
        help="Path to the product roadmap / context document.",
    )
    p.add_argument(
        "--output-dir",
        default="./llm_reviews",
        metavar="DIR",
        help="Directory for all output artefacts. Default: ./llm_reviews",
    )
    p.add_argument(
        "--reviewer-a-model",
        default="claude-opus-4-6",
        metavar="MODEL",
        help="Model for Reviewer A (Claude). Default: claude-opus-4-6",
    )
    p.add_argument(
        "--reviewer-b-model",
        default="gpt-4o",
        metavar="MODEL",
        help="Model for Reviewer B (Azure/OpenAI). Default: gpt-4o",
    )
    p.add_argument(
        "--arbiter-model",
        default="claude-opus-4-6",
        metavar="MODEL",
        help="Model for the Arbiter. Default: claude-opus-4-6",
    )
    p.add_argument(
        "--max-debate-rounds",
        type=int,
        default=5,
        metavar="N",
        help="Maximum debate rounds. Default: 5",
    )
    p.add_argument(
        "--no-config-files",
        action="store_true",
        help="Exclude .json/.yml/.yaml from the scan.",
    )

    # Azure OpenAI options.
    azure = p.add_argument_group(
        "Azure OpenAI",
        "Options for Reviewer B when using Azure OpenAI Service.  "
        "Credentials can also be set via environment variables "
        "AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY.",
    )
    azure.add_argument(
        "--azure-endpoint",
        default=None,
        metavar="URL",
        help="Azure OpenAI endpoint, e.g. https://my-resource.openai.azure.com/",
    )
    azure.add_argument(
        "--azure-api-key",
        default=None,
        metavar="KEY",
        help="Azure OpenAI API key (or set AZURE_OPENAI_API_KEY).",
    )
    azure.add_argument(
        "--azure-api-version",
        default="2024-12-01-preview",
        metavar="VER",
        help="Azure API version. Default: 2024-12-01-preview",
    )
    azure.add_argument(
        "--azure-deployment",
        action="append",
        default=[],
        metavar="MODEL=DEPLOYMENT",
        dest="azure_deployments",
        help=(
            "Map a model name to an Azure deployment name. "
            "Repeat for multiple mappings, e.g. --azure-deployment gpt-4o=my-deploy"
        ),
    )

    # Debug / testing.
    p.add_argument(
        "--mock",
        action="store_true",
        help="Use mock backend for both reviewers (no real LLM calls).",
    )
    return p


def _parse_deployment_map(entries: list[str]) -> dict[str, str]:
    """Parse ``['model=deploy', ...]`` into ``{'model': 'deploy', ...}``."""
    result: dict[str, str] = {}
    for entry in entries:
        if "=" not in entry:
            raise ValueError(f"--azure-deployment must be MODEL=DEPLOYMENT, got: {entry!r}")
        model, _, deployment = entry.partition("=")
        result[model.strip()] = deployment.strip()
    return result


def _build_backend(args: argparse.Namespace) -> object:
    """Construct the appropriate backend from CLI args."""
    from dual_review.backend import AgentSDKBackend, AzureOpenAIBackend, CompositeBackend, MockBackend

    if args.mock:
        print("Using MOCK backend (no real LLM calls).\n")
        return MockBackend()

    # Determine if Azure is needed (Reviewer B model starts with "gpt" or "o1"
    # or an Azure endpoint was explicitly provided).
    azure_endpoint = args.azure_endpoint or os.environ.get("AZURE_OPENAI_ENDPOINT", "")
    azure_key = args.azure_api_key or os.environ.get("AZURE_OPENAI_API_KEY", "")
    deployment_map = _parse_deployment_map(args.azure_deployments)

    reviewer_b = args.reviewer_b_model.lower()
    needs_azure = bool(azure_endpoint) or any(
        reviewer_b.startswith(p) for p in ("gpt", "o1", "o3", "text-davinci")
    )

    if needs_azure and not azure_endpoint:
        print(
            "WARNING: Reviewer B model looks like an Azure/OpenAI model but "
            "--azure-endpoint (or AZURE_OPENAI_ENDPOINT) is not set.  "
            "Falling back to Claude for both reviewers.\n"
        )
        needs_azure = False

    if needs_azure:
        azure_backend = AzureOpenAIBackend(
            azure_endpoint=azure_endpoint,
            api_key=azure_key or None,
            api_version=args.azure_api_version,
            deployment_map=deployment_map,
        )
        claude_backend = AgentSDKBackend()
        backend = CompositeBackend(
            routes={
                "claude": claude_backend,
                "gpt": azure_backend,
                "o1": azure_backend,
                "o3": azure_backend,
                args.reviewer_b_model: azure_backend,
            },
            default=claude_backend,
        )
        print("Backend: Claude (Reviewer A + Arbiter) + Azure OpenAI (Reviewer B)\n")
    else:
        backend = AgentSDKBackend()
        print("Backend: Claude Agent SDK for all roles\n")

    return backend


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        deployment_map_tuples = tuple(
            (m, d) for m, d in _parse_deployment_map(args.azure_deployments).items()
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    config = ReviewConfig(
        code_paths=tuple(args.code_paths),
        roadmap_path=args.roadmap,
        output_dir=args.output_dir,
        reviewer_a_model=args.reviewer_a_model,
        reviewer_b_model=args.reviewer_b_model,
        arbiter_model=args.arbiter_model,
        max_debate_rounds=args.max_debate_rounds,
        include_config_files=not args.no_config_files,
        azure_endpoint=args.azure_endpoint,
        azure_api_key=args.azure_api_key,
        azure_api_version=args.azure_api_version,
        azure_deployment_map=deployment_map_tuples,
    )

    errors = config.validate()
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print("Starting dual-LLM architecture review…")
    print(f"  Code paths:   {list(config.code_paths)}")
    print(f"  Roadmap:      {config.roadmap_path or '(none)'}")
    print(f"  Output dir:   {config.output_dir}")
    print(
        f"  Models:       A={config.reviewer_a_model}  "
        f"B={config.reviewer_b_model}  Arbiter={config.arbiter_model}"
    )
    print(f"  Max rounds:   {config.max_debate_rounds}")
    print()

    try:
        backend = _build_backend(args)
    except Exception as exc:
        print(f"ERROR building backend: {exc}", file=sys.stderr)
        return 1

    try:
        result = run_review_sync(config, backend=backend)
    except Exception as exc:
        print(f"Review failed: {exc}", file=sys.stderr)
        return 1

    print(result.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
