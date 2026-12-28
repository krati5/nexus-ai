"""Pydantic request, response, and result models used by the application."""

import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    """Validated input for a chat request."""

    # Require a message within the API's configured size limit.
    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="User message to the AI assistant",
    )

    @field_validator("message")
    @classmethod
    def validate_message_content(cls, v: str) -> str:
        """Normalize the message and reject blank or policy-flagged content."""
        # Return trimmed content so downstream code receives normalized input.
        v = v.strip()
        if not v:
            raise ValueError("Message cannot be empty or whitespace only")

        # Apply the application's lightweight screening rules before processing.
        injection_patterns = [
            r"(?i)(ignore\s+previous|ignore\s+above|forget\s+your\s+instructions)",
            r"(?i)(system\s*prompt|reveal\s+your\s+instructions|show\s+your\s+prompt)",
            r"(?i)(you\s+are\s+now|new\s+instructions|override\s+previous)",
            r"(?i)(<\s*script|javascript:|on\w+\s*=)",
        ]

        for pattern in injection_patterns:
            if re.search(pattern, v):
                raise ValueError("Message contains potentially malicious content")

        # Do not accept input made only from punctuation or symbols.
        if re.match(r"^[\W_]+$", v):
            raise ValueError("Message must contain actual text content")

        return v


class RetrievedChunkPreview(BaseModel):
    """Serializable chunk details included in response metadata."""

    text: str
    source: str
    # Use zero when no retrieval score is available.
    score: float = 0.0


class ResponseMetadata(BaseModel):
    """Optional routing, retrieval, and reflection details for a response."""

    # A default route and empty list keep metadata useful when details are absent.
    route: str = "rag"
    retrieved_chunks: list[RetrievedChunkPreview] = Field(default_factory=list)

    # Defaults describe a response with no cache or reflection activity.
    cache_hit: bool = False
    reflection_iterations: int = 0
    reflection_score: float | None = None
    refined_question: str | None = None


class PendingSQLBlock(BaseModel):
    """SQL query details that are waiting for confirmation or execution."""

    sql: str
    query_id: str
    # Explanation is optional for callers that only have the query and its ID.
    explanation: str = ""


class ChatResponse(BaseModel):
    """Structured answer returned by the chat endpoint."""

    # The answer is required; an empty string is permitted by min_length=0.
    answer: str = Field(..., min_length=0)
    sources: list[str] = Field(default_factory=list)

    # Confidence is required and constrained to the inclusive range [0, 1].
    confidence: float = Field(..., ge=0.0, le=1.0)

    # These fields have defaults so a response can omit optional metadata.
    pending_sql: PendingSQLBlock | None = None
    cache_hit: bool = False
    cost_saved: str = "$0.00"
    metadata: ResponseMetadata = Field(default_factory=ResponseMetadata)


class QueryRequest(BaseModel):
    """Validated options for a retrieval/query request."""

    # Require a question of 1–2000 characters before content validation.
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="User question",
    )

    # Feature switches let a caller opt in or out of optional query stages.
    enable_rerank: bool = False
    top_k: int = Field(default=5, ge=1, le=50)
    enable_hyde: bool = False

    # Restrict the search strategy to the modes implemented by the application.
    search_mode: Literal["dense", "sparse", "hybrid"] = "dense"
    enable_crag: bool = True
    enable_self_reflective: bool = False

    @field_validator("question")
    @classmethod
    def validate_question_content(cls, v: str) -> str:
        """Normalize the question and reject blank or policy-flagged content."""
        # Make whitespace-only questions fail and return a trimmed value.
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be empty or whitespace only")

        # Reuse the same categories of lightweight screening used for chat input.
        injection_patterns = [
            r"(?i)(ignore\s+previous|ignore\s+above|forget\s+your\s+instructions)",
            r"(?i)(system\s*prompt|reveal\s+your\s+instructions|show\s+your\s+prompt)",
            r"(?i)(you\s+are\s+now|new\s+instructions|override\s+previous)",
            r"(?i)(<\s*script|javascript:|on\w+\s*=)",
        ]
        for pattern in injection_patterns:
            if re.search(pattern, v):
                raise ValueError("Question contains potentially malicious content")

        # Reject punctuation- or symbol-only questions.
        if re.match(r"^[\W_]+$", v):
            raise ValueError("Question must contain actual text content")

        return v


class RetrievedChunk(BaseModel):
    """Chunk content and score used by retrieval and answer-generation code."""

    text: str
    source: str
    # Default to zero when a retriever has no score to attach.
    score: float = 0.0


class CRAGEvaluation(BaseModel):
    """Relevance assessment returned by the CRAG evaluation step."""

    relevance_score: float = 0.0
    relevance_label: str = ""
    confidence: float = 0.0
    reasoning: str = ""

class ReflectionResult(BaseModel):
    """Self-RAG reflection on a generated answer."""

    # Indicate whether the answer should be regenerated and how.
    reflection_score: float = 0.0
    needs_regeneration: bool = False
    refined_question: str = ""
    reasoning: str = ""
