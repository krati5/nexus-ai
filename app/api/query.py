"""Authenticated query endpoints for RAG answers and pending SQL approval."""

import uuid
from app.config import settings
from fastapi import APIRouter, Depends, HTTPException
from langgraph.types import Command
from pydantic import BaseModel

from app.middleware.rate_limiter import is_allowed_user
from app.security.content_moderation import moderate_and_redact
from app.security.input_guard import check_input_safe
from app.security.input_restructuring import count_tokens, restructure_input
from app.security.token_budget import check_budget, consume_budget

from app.core.graph import graph
from app.middleware.auth import User, get_current_user
from app.models import ChatResponse, QueryRequest, PendingSQLBlock



router = APIRouter(tags=["query"])


def _estimate_tokens(question: str) -> int:
    """Estimate request cost as input tokens plus reserved output tokens."""
    return count_tokens(question) + settings.reserved_output_tokens


class SqlExecuteRequest(BaseModel):
    """Input needed to resume a pending SQL operation."""

    query_id: str
    approved: bool




@router.post("/query", response_model=ChatResponse)
async def query(
    body: QueryRequest,
    user: User = Depends(get_current_user),
) -> ChatResponse:
    """Authenticate, validate, and route a user's question through the graph."""
    # Enforce the configured per-user request rate before doing model work.
    allowed, _, _ = is_allowed_user(
        user.username,
        limit=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
    )
    if not allowed:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # Check the per-user daily budget, reserving tokens for the response.
    # Reserve output tokens in addition to the measured question tokens.
    estimated = _estimate_tokens(body.question)
    ok, remaining = check_budget(user.username, estimated)
    if not ok:
        raise HTTPException(
            status_code=429,
            detail=(
                f"You have {remaining} tokens remaining today; "
                f"this request estimated to use {estimated}."
            ),
        )

    # Normalize or reduce long input before sending it to the processing graph.
    restructured, _method = restructure_input(body.question)

    # Reject requests that fail the application's input-safety screening.
    guard_allowed, guard_reason = check_input_safe(restructured)
    if not guard_allowed:
        raise HTTPException(status_code=400, detail=f"injection_blocked: {guard_reason}")

    # Apply inbound moderation and use the returned redacted text downstream.
    mod_allowed, moderated_in, mod_reason = moderate_and_redact(restructured)
    if not mod_allowed:
        raise HTTPException(status_code=400, detail=f"content_blocked: {mod_reason}")

    # Forward the query options from the validated request model as graph flags.
    flags = {
        "top_k": body.top_k,
        "search_mode": body.search_mode,
        "enable_rerank": body.enable_rerank,
        "enable_hyde": body.enable_hyde,
        "enable_crag": body.enable_crag,
        "enable_self_reflective": body.enable_self_reflective,
    }

    # LangGraph uses this per-request thread ID to track the run and any pause.
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    # The graph receives only the moderated question, user identity, and options.
    result = graph.invoke(
        {
            "question": moderated_in,
            "user_id": user.username,
            "flags": flags,
        },
        config=config,
    )

    # A graph interrupt indicates that SQL approval is pending, not a final answer.
    if "__interrupt__" in result:
        intr = result["__interrupt__"][0].value
        return ChatResponse(
            answer="",
            sources=[],
            confidence=0.0,
            pending_sql=PendingSQLBlock(
                sql=intr.get("sql", ""),
                query_id=thread_id,
                explanation=intr.get("explanation", ""),
            ),
        )

    # Convert the graph state to the public response model, using safe defaults.
    response = ChatResponse(
        answer=result.get("final_answer", ""),
        sources=result.get("sources", []),
        confidence=result.get("confidence", 0.0),
        cache_hit=result.get("cache_hit", False),
        metadata=result.get("metadata", {}),
    )

    # Check and redact the generated answer before sending it to the user.
    out_allowed, redacted, _ = moderate_and_redact(response.answer)
    if not out_allowed:
        raise HTTPException(status_code=500, detail="output_blocked")
    response.answer = redacted

    # Charge the estimate only after graph execution and output checks succeed.
    consume_budget(user.username, estimated)

    return response


@router.post("/query/sql/execute", response_model=ChatResponse)
async def execute_sql(
    body: SqlExecuteRequest,
    user: User = Depends(get_current_user),
) -> ChatResponse:
    """Resume a pending graph operation with the user's SQL approval choice."""
    # Resume the same graph thread created when the query was interrupted.
    config = {"configurable": {"thread_id": body.query_id}}

    # LangGraph continues the paused operation using the submitted approval value.
    result = graph.invoke(
        Command(resume={"approved": body.approved}),
        config=config,
    )

    # Map the resumed graph state to the same response contract as /query.
    return ChatResponse(
        answer=result.get("final_answer", "SQL query was not approved."),
        sources=result.get("sources", []),
        confidence=result.get("confidence", 0.0),
        cache_hit=result.get("cache_hit", False),
        metadata=result.get("metadata", {}),
    )
