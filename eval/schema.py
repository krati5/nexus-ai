"""Pydantic schema and loader for YAML evaluation questions."""

# BIG PICTURE: defines what a valid test question looks like and loads the
# YAML file. Bad data fails here, before any paid API call is made.
from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

# Literal[...] means "only these exact values are allowed".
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


# A Pydantic model: it checks each field's type when an object is created.
# "golden" means a trusted, hand-written test case.
class Golden(BaseModel):
    """Validated shape of one evaluation question and its expected results."""

    # "..." means required. The pattern is a regular expression:
    # q- followed by exactly three digits.
    # Stable ID format keeps question references consistent (for example, q-001).
    id: str = Field(..., pattern=r"^q-\d{3}$")
    # User query submitted to the system under evaluation.
    question: str = Field(..., min_length=1)
    # Which query path the evaluation should exercise.
    intent: INTENT
    # Expected source documents that support a correct response.
    golden_sources: list[str] = Field(..., min_length=1)
    # Note: the runner does not search the answer for these words. It passes
    # them to RAGAS as the reference answer.
    # Terms the evaluation expects to find in the generated answer.
    golden_answer_keywords: list[str] = Field(..., min_length=1)
    # Feature category this question is intended to demonstrate.
    demonstrates_feature: FEATURE
    # The two "expected_..." fields and "notes" are documentation for people.
    # The runner never checks them.
    # Expected outcome for the baseline system, before the feature is applied.
    expected_baseline: Literal["pass", "fail"]
    # The system with the evaluated feature is expected to pass this question.
    expected_with_feature: Literal["pass"]
    # Free-form explanation for maintainers of the question set.
    notes: str
    # default_factory=list gives each object its own new empty list.
    # Optional terms that should not appear in the generated answer.
    forbidden_keywords: list[str] = Field(default_factory=list)

    # A decorator (@...) changes how the function below it is used. This one
    # runs after all fields are checked. It repeats what Literal["pass"] already does.
    @model_validator(mode="after")
    def check_expected_with_feature(self) -> "Golden":
        """Explicitly enforce the expected pass result after model validation."""
        if self.expected_with_feature != "pass":
            raise ValueError("expected_with_feature must be 'pass'")
        return self


# str | Path means either type is accepted.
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

    # A set drops repeats, so a shorter set means some ID appears twice.
    # IDs must be unique so each question can be referenced unambiguously.
    ids = [g.id for g in goldens]
    if len(ids) != len(set(ids)):
        duplicates = {i for i in ids if ids.count(i) > 1}
        raise ValueError(f"Duplicate golden IDs found: {duplicates}")

    # Report uncovered feature labels without blocking the evaluation file.
    present_features = {g.demonstrates_feature for g in goldens}
    # Literal.__args__ contains the values allowed by FEATURE.
    all_features = set(FEATURE.__args__)  # type: ignore[attr-defined]
    # Subtracting sets leaves the labels that no question uses.
    missing = all_features - present_features
    if missing:
        import warnings

        warnings.warn(f"No golden entries for features: {missing} (OK if demo-only)")

    return goldens