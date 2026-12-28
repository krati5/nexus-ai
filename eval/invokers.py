"""Adapters that invoke the application during an evaluation run."""

# BIG PICTURE: the only place where the evaluation calls your application.
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

# The "app" package is your application. It is outside the eval folder.
from app.config import settings
from app.models import ChatResponse, RetrievedChunk
from app.services.rag_service import run_rag_with_trace_no_cache


# A custom error type, so the runner can tell "cannot test this" apart
# from other failures. "pass" means the class adds nothing of its own.
class SkippedIntent(Exception):
    """Signal that an evaluation question is unsupported in the chosen mode."""

    pass


# ABC = abstract base class: a template that cannot be used on its own.
# Each subclass must write its own invoke().
class Invoker(ABC):
    """Common interface for evaluation modes that run a question."""

    # "..." below is an intentionally empty body.
    # Concrete invokers must return both the application response and retrieved
    # chunks so the evaluator can score answers and their supporting context.
    @abstractmethod
    def invoke(
        self, question: str, flags: dict, intent: str
    ) -> tuple[ChatResponse, list[RetrievedChunk]]:
        ...


class ServiceInvoker(Invoker):
    """Call application services directly instead of making an HTTP request."""

    # A set. "sql" and "hybrid" questions are not in it, so they are skipped.
    # This direct-service adapter currently supports retrieval and web fallback.
    SUPPORTED_INTENTS = {"rag", "web_fallback"}

    def invoke(
        self, question: str, flags: dict, intent: str
    ) -> tuple[ChatResponse, list[RetrievedChunk]]:
        # "raise" stops this function immediately; run_ragas.py catches the error.
        # Unsupported paths are skipped rather than reported as failed answers.
        if intent not in self.SUPPORTED_INTENTS:
            raise SkippedIntent(f"intent={intent} not supported in service mode")

        # A web-fallback question cannot run without the configured search key.
        if intent == "web_fallback" and not settings.tavily_api_key:
            raise SkippedIntent("tavily_unset: TAVILY_API_KEY not configured")

        # Returns two things as a tuple: (response, retrieved chunks).
        # "intent" is not passed on, so the app decides for itself how to answer.
        # Disable the query cache so the evaluation exercises the configured
        # retrieval/answer path and returns its context trace.
        return run_rag_with_trace_no_cache(question, flags)
