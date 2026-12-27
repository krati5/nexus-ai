"""Pydantic schema and loader for YAML evaluation questions."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

# Only these query types are valid in the evaluation question file.
INTENT = Literal["rag", "sql", "hybrid", "web_fallback"]

# Feature labels used to group questions by the capability they evaluate.
FEATURE = Literal[
    "baseline",
    "sparse",
    "dense",
    "hybrid",
    "rerank",
    "hyde",
    "crag",
    "self_rag",
    "sql",
    "hybrid_rag_sql",
    "security",
    "wild",
]


class Golden(BaseModel):
    """Validated shape of one evaluation question and its expected results."""

    # Stable ID format keeps question references consistent (for example, q-001).
    id: str = Field(..., pattern=r"^q-\d{3}$")
    # User query submitted to the system under evaluation.
    question: str = Field(..., min_length=1)
    # Which query path the evaluation should exercise.
    intent: INTENT
    # Expected source documents that support a correct response.
    golden_sources: list[str] = Field(..., min_length=1)
    # Terms the evaluation expects to find in the generated answer.
    golden_answer_keywords: list[str] = Field(..., min_length=1)
    # Feature category this question is intended to demonstrate.
    demonstrates_feature: FEATURE
    # Expected outcome for the baseline system, before the feature is applied.
    expected_baseline: Literal["pass", "fail"]
    # The system with the evaluated feature is expected to pass this question.
    expected_with_feature: Literal["pass"]
    # Free-form explanation for maintainers of the question set.
    notes: str
    # Optional terms that should not appear in the generated answer.
    forbidden_keywords: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_expected_with_feature(self) -> "Golden":
        """Explicitly enforce the expected pass result after model validation."""
        if self.expected_with_feature != "pass":
            raise ValueError("expected_with_feature must be 'pass'")
        return self


def load_goldens(path: str | Path) -> list[Golden]:
    """Read, validate, and return evaluation questions from a YAML file.

    Invalid YAML structure or question data raises an error. Repeated IDs also
    raise an error, while feature categories with no questions only warn.
    """
    # Accept either a path string or an already constructed Path.
    path = Path(path)
    # safe_load parses YAML without constructing arbitrary Python objects.
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))

    # The file must contain a YAML list, with one question mapping per entry.
    if not isinstance(raw, list):
        raise ValueError(f"Expected YAML root to be a list, got {type(raw).__name__}")

    # Pydantic validates every mapping against Golden's types and constraints.
    goldens = [Golden.model_validate(entry) for entry in raw]

    # IDs must be unique so each question can be referenced unambiguously.
    ids = [g.id for g in goldens]
    if len(ids) != len(set(ids)):
        duplicates = {i for i in ids if ids.count(i) > 1}
        raise ValueError(f"Duplicate golden IDs found: {duplicates}")

    # Report uncovered feature labels without blocking the evaluation file.
    present_features = {g.demonstrates_feature for g in goldens}
    # Literal.__args__ contains the values allowed by FEATURE.
    all_features = set(FEATURE.__args__)  # type: ignore[attr-defined]
    missing = all_features - present_features
    if missing:
        import warnings

        warnings.warn(f"No golden entries for features: {missing} (OK if demo-only)")

    return goldens