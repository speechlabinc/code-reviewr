"""Backend abstraction for LLM interactions.

Provides a clean seam between the orchestration logic and the actual LLM
provider.  Implementations:

- :class:`AgentSDKBackend` — uses the Claude Agent SDK with tool-using agents.
- :class:`AzureOpenAIBackend` — uses Azure OpenAI for reasoning/structured calls.
- :class:`CompositeBackend` — routes calls to different backends by model name.
- :class:`MockBackend` — deterministic fake for testing.

The orchestration layer (:mod:`dual_review.orchestrator`) depends only on
:class:`ReviewBackend`, so swapping implementations is trivial.
"""

from __future__ import annotations

import abc
import asyncio
import json
import re
from typing import Any, Sequence


class ReviewBackend(abc.ABC):
    """Abstract interface for all LLM interactions in the review pipeline.

    Every method is async to support the Agent SDK's async API.
    """

    @abc.abstractmethod
    async def run_tool_agent(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        cwd: str,
        tools: Sequence[str] = ("Read", "Grep", "Glob"),
    ) -> str:
        """Run an agent that can use filesystem tools.

        Used for initial reviews where the agent actively browses the codebase.
        Returns the agent's final text output.
        """

    @abc.abstractmethod
    async def run_reasoning(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        """Run a pure-reasoning call (no tools).

        Used for debate turns.  Returns the model's text response.
        """

    @abc.abstractmethod
    async def run_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        output_schema: dict[str, Any],
    ) -> dict[str, Any]:
        """Run a call that returns validated structured JSON.

        Used for the arbiter synthesis.  The SDK validates the output against
        *output_schema* automatically.
        """


class AgentSDKBackend(ReviewBackend):
    """Real implementation using ``claude-agent-sdk``.

    Requires ``ANTHROPIC_API_KEY`` in the environment.
    """

    async def run_tool_agent(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        cwd: str,
        tools: Sequence[str] = ("Read", "Grep", "Glob"),
    ) -> str:
        from claude_agent_sdk import ClaudeAgentOptions, query as sdk_query

        options = ClaudeAgentOptions(
            system_prompt=system_prompt,
            model=model,
            allowed_tools=list(tools),
            cwd=cwd,
            max_turns=30,
        )

        parts: list[str] = []
        async for message in sdk_query(prompt=user_prompt, options=options):
            # Collect text from AssistantMessage content blocks.
            if hasattr(message, "content"):
                for block in message.content:
                    if hasattr(block, "text"):
                        parts.append(block.text)
            # Also capture the final result text.
            if hasattr(message, "result") and message.result:
                parts.append(message.result)
        return "\n".join(parts) if parts else ""

    async def run_reasoning(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        from claude_agent_sdk import ClaudeAgentOptions, query as sdk_query

        options = ClaudeAgentOptions(
            system_prompt=system_prompt,
            model=model,
            allowed_tools=[],
            max_turns=1,
        )

        parts: list[str] = []
        async for message in sdk_query(prompt=user_prompt, options=options):
            if hasattr(message, "content"):
                for block in message.content:
                    if hasattr(block, "text"):
                        parts.append(block.text)
            if hasattr(message, "result") and message.result:
                parts.append(message.result)
        return "\n".join(parts) if parts else ""

    async def run_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        output_schema: dict[str, Any],
    ) -> dict[str, Any]:
        from claude_agent_sdk import ClaudeAgentOptions, query as sdk_query

        options = ClaudeAgentOptions(
            system_prompt=system_prompt,
            model=model,
            allowed_tools=[],
            max_turns=1,
            output_format={"type": "json_schema", "schema": output_schema},
        )

        result_data: dict[str, Any] | None = None
        text_parts: list[str] = []

        async for message in sdk_query(prompt=user_prompt, options=options):
            if hasattr(message, "structured_output") and message.structured_output:
                result_data = message.structured_output
            if hasattr(message, "content"):
                for block in message.content:
                    if hasattr(block, "text"):
                        text_parts.append(block.text)

        if result_data is not None:
            return result_data

        # Fallback: try to parse text as JSON.
        raw = "\n".join(text_parts)
        return json.loads(raw)


class AzureOpenAIBackend(ReviewBackend):
    """Backend using Azure OpenAI Service.

    Requires the ``openai`` package and Azure credentials.

    Parameters
    ----------
    azure_endpoint:
        The Azure OpenAI endpoint URL, e.g.
        ``https://my-resource.openai.azure.com/``.
    api_key:
        Azure OpenAI API key.  If ``None``, reads from ``AZURE_OPENAI_API_KEY``
        environment variable.
    api_version:
        Azure API version string.  Defaults to ``"2024-12-01-preview"``.
    default_deployment:
        Default deployment name to use when the model identifier doesn't match
        an explicit mapping.
    deployment_map:
        Optional dict mapping model identifier strings to Azure deployment
        names.  E.g. ``{"codex-latest": "gpt-4o-deployment"}``.
    """

    def __init__(
        self,
        azure_endpoint: str | None = None,
        api_key: str | None = None,
        api_version: str = "2024-12-01-preview",
        default_deployment: str | None = None,
        deployment_map: dict[str, str] | None = None,
    ) -> None:
        import os

        self._endpoint = azure_endpoint or os.environ.get("AZURE_OPENAI_ENDPOINT", "")
        self._api_key = api_key or os.environ.get("AZURE_OPENAI_API_KEY", "")
        self._api_version = api_version
        self._default_deployment = default_deployment
        self._deployment_map = deployment_map or {}
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            from openai import AsyncAzureOpenAI

            self._client = AsyncAzureOpenAI(
                azure_endpoint=self._endpoint,
                api_key=self._api_key,
                api_version=self._api_version,
            )
        return self._client

    def _resolve_deployment(self, model: str) -> str:
        """Map a model identifier to an Azure deployment name."""
        if model in self._deployment_map:
            return self._deployment_map[model]
        if self._default_deployment:
            return self._default_deployment
        return model

    async def run_tool_agent(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        cwd: str,
        tools: Sequence[str] = ("Read", "Grep", "Glob"),
    ) -> str:
        """Azure models can't use Agent SDK tools, so fall back to reasoning.

        The full codebase summary is already in the user_prompt, so the
        Azure model still produces a useful review — it just can't browse
        files interactively.
        """
        return await self.run_reasoning(system_prompt, user_prompt, model)

    async def run_reasoning(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        client = self._get_client()
        deployment = self._resolve_deployment(model)
        response = await client.chat.completions.create(
            model=deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=8192,
        )
        return response.choices[0].message.content or ""

    async def run_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        output_schema: dict[str, Any],
    ) -> dict[str, Any]:
        client = self._get_client()
        deployment = self._resolve_deployment(model)

        # Azure OpenAI supports response_format with json_schema.
        response = await client.chat.completions.create(
            model=deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"{user_prompt}\n\n"
                        "Respond with ONLY a valid JSON object matching the required schema. "
                        "No markdown, no explanation — just the JSON."
                    ),
                },
            ],
            temperature=0.2,
            max_tokens=16384,
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content or "{}"
        return json.loads(raw)


class CompositeBackend(ReviewBackend):
    """Routes calls to different backends based on model name.

    Use this when Reviewer A and Reviewer B use different providers.

    Parameters
    ----------
    routes:
        Dict mapping model name prefixes/patterns to backend instances.
        E.g. ``{"claude": agent_sdk_backend, "gpt": azure_backend}``.
    default:
        Backend to use when no route matches.

    Example::

        backend = CompositeBackend(
            routes={
                "claude": AgentSDKBackend(),
                "gpt": AzureOpenAIBackend(azure_endpoint="..."),
                "codex": AzureOpenAIBackend(azure_endpoint="..."),
            },
            default=AgentSDKBackend(),
        )
    """

    def __init__(
        self,
        routes: dict[str, ReviewBackend],
        default: ReviewBackend,
    ) -> None:
        self._routes = routes
        self._default = default

    def _resolve(self, model: str) -> ReviewBackend:
        """Find the backend whose route key is a prefix of *model*."""
        model_lower = model.lower()
        for prefix, backend in self._routes.items():
            if model_lower.startswith(prefix.lower()):
                return backend
        return self._default

    async def run_tool_agent(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        cwd: str,
        tools: Sequence[str] = ("Read", "Grep", "Glob"),
    ) -> str:
        backend = self._resolve(model)
        return await backend.run_tool_agent(system_prompt, user_prompt, model, cwd, tools)

    async def run_reasoning(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        backend = self._resolve(model)
        return await backend.run_reasoning(system_prompt, user_prompt, model)

    async def run_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        output_schema: dict[str, Any],
    ) -> dict[str, Any]:
        backend = self._resolve(model)
        return await backend.run_structured(system_prompt, user_prompt, model, output_schema)


class MockBackend(ReviewBackend):
    """Deterministic mock backend for testing.

    Accepts a callable ``responder`` that receives ``(method, system_prompt,
    user_prompt)`` and returns the appropriate response.  This makes test
    setup explicit and flexible.
    """

    def __init__(
        self,
        responder: Any = None,
    ) -> None:
        self._responder = responder or _default_responder
        self.calls: list[dict[str, Any]] = []

    async def run_tool_agent(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        cwd: str,
        tools: Sequence[str] = ("Read", "Grep", "Glob"),
    ) -> str:
        self.calls.append({"method": "run_tool_agent", "model": model, "system_prompt": system_prompt})
        result = self._responder("run_tool_agent", system_prompt, user_prompt)
        if asyncio.iscoroutine(result):
            return await result
        return result

    async def run_reasoning(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        self.calls.append({"method": "run_reasoning", "model": model, "system_prompt": system_prompt})
        result = self._responder("run_reasoning", system_prompt, user_prompt)
        if asyncio.iscoroutine(result):
            return await result
        return result

    async def run_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        output_schema: dict[str, Any],
    ) -> dict[str, Any]:
        self.calls.append({"method": "run_structured", "model": model, "system_prompt": system_prompt})
        result = self._responder("run_structured", system_prompt, user_prompt)
        if asyncio.iscoroutine(result):
            return await result
        return result


def _default_responder(method: str, system_prompt: str, user_prompt: str) -> Any:
    """Fallback responder that returns minimal valid responses."""
    if method == "run_structured":
        return {
            "metadata": {"timestamp": "2026-01-01T00:00:00Z", "codebase_id": "mock", "reviewer_models": []},
            "product_context": "Mock context.",
            "system_architecture": {"summary": "Mock architecture."},
            "data_model": {"summary": "Mock data model."},
            "ai_pipeline": {"summary": "Mock pipeline."},
            "roadmap_alignment": {"summary": "Mock alignment."},
            "documentation_gaps": ["Mock gap."],
            "recommended_fixes": [{"area": "Mock", "recommendation": "Mock fix."}],
            "open_questions": ["Mock question."],
        }
    return "Mock response."
