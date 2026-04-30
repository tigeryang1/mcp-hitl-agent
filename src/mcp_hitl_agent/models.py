from __future__ import annotations

from typing import Any, Literal, TypedDict


class ToolError(TypedDict):
    code: str
    message: str


class ToolResult(TypedDict, total=False):
    success: bool
    data: dict[str, Any]
    error: ToolError


class ActionPlan(TypedDict, total=False):
    tool: str
    path: str
    query: str
    table: str
    record_id: str
    updates: dict[str, Any]
    destructive: bool
    original_tool: str


class AgentState(TypedDict, total=False):
    user_input: str
    thread_id: str
    phase: Literal["planned", "needs_human", "executing", "retrying", "done", "blocked", "needs_clarification", "failed"]
    intent: str
    plan: ActionPlan
    current_action: ActionPlan
    tool_result: ToolResult | None
    error: ToolError | None
    retry_count: int
    max_retries: int
    reflection_notes: list[str]
    tool_history: list[dict[str, Any]]
    review_packet: dict[str, Any] | None
    approval_decision: str | None
    clarification_options: list[str]
    final_response: str
