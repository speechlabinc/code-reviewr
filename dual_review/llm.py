"""Legacy LLM client abstraction (deprecated).

This module is preserved for backward compatibility.  New code should use
:mod:`dual_review.backend` instead.

The :class:`LLMClient` / :class:`LLMMessage` / :class:`LLMResponse` types
are no longer used by the core pipeline, which now relies on
:class:`~dual_review.backend.ReviewBackend`.
"""

from __future__ import annotations

import abc
import dataclasses
import warnings
from typing import Sequence


@dataclasses.dataclass(frozen=True)
class LLMMessage:
    """A single message in a conversation (legacy)."""

    role: str
    content: str


@dataclasses.dataclass(frozen=True)
class LLMResponse:
    """Response from an LLM call (legacy)."""

    content: str
    model: str
    usage: dict[str, int] = dataclasses.field(default_factory=dict)


class LLMClient(abc.ABC):
    """Abstract base for LLM backends (legacy).

    .. deprecated::
        Use :class:`~dual_review.backend.ReviewBackend` instead.
    """

    @abc.abstractmethod
    def complete(
        self,
        model: str,
        messages: Sequence[LLMMessage],
        *,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Send *messages* to the specified *model* and return the response."""


class StubLLMClient(LLMClient):
    """A no-op client that raises on every call (legacy)."""

    def complete(
        self,
        model: str,
        messages: Sequence[LLMMessage],
        *,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        raise NotImplementedError(
            "StubLLMClient is deprecated. Use dual_review.backend.AgentSDKBackend or MockBackend."
        )
