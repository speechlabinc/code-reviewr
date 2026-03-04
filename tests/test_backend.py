"""Tests for ReviewBackend implementations."""

from __future__ import annotations

from typing import Any

import pytest

from dual_review.backend import (
    AzureOpenAIBackend,
    CompositeBackend,
    MockBackend,
    ReviewBackend,
)


# ------------------------------------------------------------------ #
# MockBackend
# ------------------------------------------------------------------ #


class TestMockBackend:
    async def test_run_tool_agent_records_call(self) -> None:
        backend = MockBackend()
        await backend.run_tool_agent("sys", "user", "claude-opus-4-6", "/tmp")
        assert len(backend.calls) == 1
        assert backend.calls[0]["method"] == "run_tool_agent"

    async def test_run_reasoning_records_call(self) -> None:
        backend = MockBackend()
        await backend.run_reasoning("sys", "user", "claude-opus-4-6")
        assert len(backend.calls) == 1
        assert backend.calls[0]["method"] == "run_reasoning"

    async def test_run_structured_returns_dict(self) -> None:
        backend = MockBackend()
        result = await backend.run_structured("sys", "user", "claude-opus-4-6", {})
        assert isinstance(result, dict)
        assert "metadata" in result

    async def test_custom_responder(self) -> None:
        def my_responder(method: str, system: str, user: str) -> Any:
            return "custom"

        backend = MockBackend(responder=my_responder)
        result = await backend.run_reasoning("sys", "user", "model")
        assert result == "custom"

    async def test_multiple_calls_tracked(self) -> None:
        backend = MockBackend()
        await backend.run_tool_agent("s", "u", "m", "/")
        await backend.run_reasoning("s", "u", "m")
        await backend.run_reasoning("s", "u", "m")
        assert len(backend.calls) == 3

    def test_is_review_backend_subclass(self) -> None:
        assert issubclass(MockBackend, ReviewBackend)


# ------------------------------------------------------------------ #
# CompositeBackend
# ------------------------------------------------------------------ #


class TestCompositeBackend:
    def _make_tracking_backend(self, name: str) -> MockBackend:
        """Return a MockBackend whose responses embed the given name."""
        def responder(method: str, system: str, user: str) -> Any:
            if method == "run_structured":
                return {
                    "metadata": {"timestamp": "t", "codebase_id": name, "reviewer_models": []},
                    "product_context": name,
                    "system_architecture": {},
                    "data_model": {},
                    "ai_pipeline": {},
                    "roadmap_alignment": {},
                    "documentation_gaps": [],
                    "recommended_fixes": [],
                    "open_questions": [],
                }
            return f"response-from-{name}"

        return MockBackend(responder=responder)

    async def test_routes_claude_model_to_correct_backend(self) -> None:
        claude_b = self._make_tracking_backend("claude")
        azure_b = self._make_tracking_backend("azure")
        composite = CompositeBackend(
            routes={"claude": claude_b, "gpt": azure_b},
            default=claude_b,
        )
        result = await composite.run_reasoning("sys", "user", "claude-opus-4-6")
        assert result == "response-from-claude"
        assert len(claude_b.calls) == 1
        assert len(azure_b.calls) == 0

    async def test_routes_gpt_model_to_azure_backend(self) -> None:
        claude_b = self._make_tracking_backend("claude")
        azure_b = self._make_tracking_backend("azure")
        composite = CompositeBackend(
            routes={"claude": claude_b, "gpt": azure_b},
            default=claude_b,
        )
        result = await composite.run_reasoning("sys", "user", "gpt-4o")
        assert result == "response-from-azure"
        assert len(azure_b.calls) == 1
        assert len(claude_b.calls) == 0

    async def test_falls_back_to_default_for_unknown_model(self) -> None:
        default_b = self._make_tracking_backend("default")
        composite = CompositeBackend(routes={}, default=default_b)
        result = await composite.run_reasoning("sys", "user", "unknown-model-xyz")
        assert result == "response-from-default"

    async def test_run_tool_agent_routes_correctly(self) -> None:
        claude_b = self._make_tracking_backend("claude")
        azure_b = self._make_tracking_backend("azure")
        composite = CompositeBackend(
            routes={"claude": claude_b, "gpt": azure_b},
            default=claude_b,
        )
        await composite.run_tool_agent("sys", "user", "gpt-4o", "/tmp")
        assert len(azure_b.calls) == 1
        assert azure_b.calls[0]["method"] == "run_tool_agent"

    async def test_run_structured_routes_correctly(self) -> None:
        claude_b = self._make_tracking_backend("claude")
        azure_b = self._make_tracking_backend("azure")
        composite = CompositeBackend(
            routes={"claude": claude_b, "gpt": azure_b},
            default=claude_b,
        )
        result = await composite.run_structured("sys", "user", "gpt-4o", {})
        assert result["product_context"] == "azure"

    async def test_prefix_matching_is_case_insensitive(self) -> None:
        claude_b = self._make_tracking_backend("claude")
        azure_b = self._make_tracking_backend("azure")
        composite = CompositeBackend(
            routes={"Claude": claude_b, "GPT": azure_b},
            default=claude_b,
        )
        result = await composite.run_reasoning("sys", "user", "claude-sonnet-4-6")
        assert result == "response-from-claude"

    def test_is_review_backend_subclass(self) -> None:
        assert issubclass(CompositeBackend, ReviewBackend)


# ------------------------------------------------------------------ #
# AzureOpenAIBackend (unit tests — no network calls)
# ------------------------------------------------------------------ #


class TestAzureOpenAIBackend:
    def test_is_review_backend_subclass(self) -> None:
        assert issubclass(AzureOpenAIBackend, ReviewBackend)

    def test_resolve_deployment_uses_map(self) -> None:
        backend = AzureOpenAIBackend(
            azure_endpoint="https://x.openai.azure.com/",
            deployment_map={"gpt-4o": "my-gpt4o-deploy"},
        )
        assert backend._resolve_deployment("gpt-4o") == "my-gpt4o-deploy"

    def test_resolve_deployment_uses_default(self) -> None:
        backend = AzureOpenAIBackend(
            azure_endpoint="https://x.openai.azure.com/",
            default_deployment="my-default",
        )
        assert backend._resolve_deployment("unknown-model") == "my-default"

    def test_resolve_deployment_falls_back_to_model_name(self) -> None:
        backend = AzureOpenAIBackend(azure_endpoint="https://x.openai.azure.com/")
        assert backend._resolve_deployment("gpt-4o") == "gpt-4o"

    def test_reads_endpoint_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://env.openai.azure.com/")
        backend = AzureOpenAIBackend()
        assert backend._endpoint == "https://env.openai.azure.com/"

    def test_reads_api_key_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "env-key-123")
        backend = AzureOpenAIBackend()
        assert backend._api_key == "env-key-123"

    def test_explicit_values_override_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://env.openai.azure.com/")
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "env-key")
        backend = AzureOpenAIBackend(
            azure_endpoint="https://explicit.openai.azure.com/",
            api_key="explicit-key",
        )
        assert backend._endpoint == "https://explicit.openai.azure.com/"
        assert backend._api_key == "explicit-key"
