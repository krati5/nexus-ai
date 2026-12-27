"""Adapters that invoke the application during an evaluation run."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.config import settings
from app.models import ChatResponse, RetrievedChunk
from app.services.rag_service import run_rag_with_trace_no_cache


class SkippedIntent(Exception):
    """Signal that an evaluation question is unsupported in the chosen mode."""

    pass


class Invoker(ABC):
    """Common interface for evaluation modes that run a question."""

    # Concrete invokers must return both the application response and retrieved
    # chunks so the evaluator can score answers and their supporting context.
    @abstractmethod
    def invoke(
        self, question: str, flags: dict, intent: str
    ) -> tuple[ChatResponse, list[RetrievedChunk]]:
        ...


class ServiceInvoker(Invoker):
    """Call application services directly instead of making an HTTP request."""

    # This direct-service adapter currently supports retrieval and web fallback.
    SUPPORTED_INTENTS = {"rag", "web_fallback"}

    def invoke(
        self, question: str, flags: dict, intent: str
    ) -> tuple[ChatResponse, list[RetrievedChunk]]:
        # Unsupported paths are skipped rather than reported as failed answers.
        if intent not in self.SUPPORTED_INTENTS:
            raise SkippedIntent(f"intent={intent} not supported in service mode")

        # A web-fallback question cannot run without the configured search key.
        if intent == "web_fallback" and not settings.tavily_api_key:
            raise SkippedIntent("tavily_unset: TAVILY_API_KEY not configured")

        # Disable the query cache so the evaluation exercises the configured
        # retrieval/answer path and returns its context trace.
        return run_rag_with_trace_no_cache(question, flags)
