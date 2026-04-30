from __future__ import annotations

import re
from typing import Any

from langgraph.graph import END, StateGraph

from mcp_hitl_agent.models import ActionPlan, AgentState
from mcp_hitl_agent.tools import MockMCPToolAdapter


DESTRUCTIVE_TOOLS = {"delete_file", "update_record"}


def _extract_quoted(text: str) -> str | None:
    match = re.search(r'"([^"]+)"', text)
    if match:
        return match.group(1)
    match = re.search(r"'([^']+)'", text)
    return match.group(1) if match else None


def _normalize_file_query(target: str) -> str:
    normalized = target.replace(".md", "").replace(".txt", "").replace("/", " ").replace("_", " ").strip()
    normalized = re.sub(r"\b(the|a|an)\b", " ", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\s{2,}", " ", normalized).strip()
    return normalized


def _to_doc_path(target: str) -> str:
    cleaned = target.strip().strip("/")
    if cleaned.startswith("docs/") or cleaned.startswith("notes/"):
        return f"/{cleaned}"
    slug = cleaned.lower().replace(" ", "_")
    if not slug.endswith(".md") and not slug.endswith(".txt"):
        slug = f"{slug}.md"
    return f"/docs/{slug}"


def plan_request(state: AgentState) -> AgentState:
    text = state["user_input"].lower()
    quoted = _extract_quoted(state["user_input"])
    plan: ActionPlan
    intent = "read"

    if any(word in text for word in ("delete", "remove")):
        intent = "delete_file"
        target = quoted or text.split("delete", 1)[1].strip()
        plan = {"tool": "delete_file", "path": _to_doc_path(target), "destructive": True}
    elif "update" in text and "user" in text:
        intent = "update_record"
        record_match = re.search(r"(usr_\d+)", state["user_input"], re.IGNORECASE)
        record_id = record_match.group(1).lower() if record_match else "unknown_user"
        status_match = re.search(r"status to ([a-zA-Z_]+)", state["user_input"], re.IGNORECASE)
        new_status = status_match.group(1).lower() if status_match else "updated"
        plan = {
            "tool": "update_record",
            "table": "users",
            "record_id": record_id,
            "updates": {"status": new_status},
            "destructive": True,
        }
    elif "user" in text or "record" in text:
        intent = "query_record"
        record_match = re.search(r"(usr_\d+)", state["user_input"], re.IGNORECASE)
        record_id = record_match.group(1).lower() if record_match else "unknown_user"
        plan = {"tool": "query_record", "table": "users", "record_id": record_id, "destructive": False}
    else:
        intent = "read_file"
        target = quoted or text.replace("read", "").replace("open", "").replace("show", "").strip()
        plan = {"tool": "read_file", "path": _to_doc_path(target), "destructive": False}

    return {
        **state,
        "intent": intent,
        "plan": plan,
        "current_action": dict(plan),
        "phase": "planned",
        "tool_history": [],
        "reflection_notes": [],
        "clarification_options": [],
        "error": None,
        "tool_result": None,
        "review_packet": None,
        "final_response": "",
    }


def approval_gate(state: AgentState) -> AgentState:
    action = state["current_action"]
    if action["tool"] not in DESTRUCTIVE_TOOLS:
        return state

    decision = state.get("approval_decision")
    if decision == "approve":
        return state
    if decision == "reject":
        return {
            **state,
            "phase": "blocked",
            "final_response": f"Human reviewer rejected {action['tool']}. No destructive action was executed.",
        }

    review_packet = {
        "thread_id": state["thread_id"],
        "tool": action["tool"],
        "arguments": {k: v for k, v in action.items() if k != "destructive"},
        "reason": "destructive_action_requires_human_approval",
        "reviewer_actions": ["approve", "reject"],
    }
    return {
        **state,
        "phase": "needs_human",
        "review_packet": review_packet,
        "final_response": "Human approval required before executing a destructive action.",
    }


def execute_action_factory(adapter: MockMCPToolAdapter):
    def execute_action(state: AgentState) -> AgentState:
        action = state["current_action"]
        tool = action["tool"]
        if tool == "read_file":
            result = adapter.read_file(action["path"])
        elif tool == "search_files":
            result = adapter.search_files(action["query"])
        elif tool == "delete_file":
            result = adapter.delete_file(action["path"])
        elif tool == "query_record":
            result = adapter.query_record(action["table"], action["record_id"])
        elif tool == "search_records":
            result = adapter.search_records(action["table"], action["query"])
        elif tool == "update_record":
            result = adapter.update_record(action["table"], action["record_id"], action["updates"])
        else:
            result = {"success": False, "error": {"code": "UNKNOWN_TOOL", "message": f"Unsupported tool {tool}."}}

        history = list(state.get("tool_history", []))
        history.append({"tool": tool, "action": dict(action), "result": result})

        new_state: AgentState = {
            **state,
            "tool_result": result,
            "tool_history": history,
            "error": result.get("error"),
            "phase": "executing",
        }

        if result.get("success"):
            if tool == "search_files":
                matches = result["data"]["matches"]
                if not matches:
                    new_state["phase"] = "failed"
                    new_state["final_response"] = f"I searched for '{action['query']}' but did not find a matching file."
                elif len(matches) == 1:
                    matched_path = matches[0]
                    new_state["current_action"] = {
                        "tool": action["original_tool"],
                        "path": matched_path,
                        "destructive": action["original_tool"] in DESTRUCTIVE_TOOLS,
                    }
                    new_state["phase"] = "retrying"
                    new_state["error"] = None
                else:
                    new_state["phase"] = "needs_clarification"
                    new_state["clarification_options"] = matches
                    new_state["final_response"] = (
                        "I found multiple matching files. Please clarify which one you want: "
                        + ", ".join(matches)
                    )
            elif tool == "search_records":
                matches = result["data"]["matches"]
                if not matches:
                    new_state["phase"] = "failed"
                    new_state["final_response"] = f"I searched {action['table']} for '{action['query']}' but found nothing."
                elif len(matches) == 1:
                    matched_id = matches[0]
                    followup: ActionPlan = {
                        "tool": action["original_tool"],
                        "table": action["table"],
                        "record_id": matched_id,
                        "destructive": action["original_tool"] in DESTRUCTIVE_TOOLS,
                    }
                    if "updates" in action:
                        followup["updates"] = action["updates"]
                    new_state["current_action"] = followup
                    new_state["phase"] = "retrying"
                    new_state["error"] = None
                else:
                    new_state["phase"] = "needs_clarification"
                    new_state["clarification_options"] = matches
                    new_state["final_response"] = (
                        "I found multiple matching records. Please clarify which one you want: "
                        + ", ".join(matches)
                    )
            elif tool == "read_file":
                new_state["phase"] = "done"
                new_state["final_response"] = result["data"]["content"]
            elif tool == "query_record":
                new_state["phase"] = "done"
                new_state["final_response"] = f"Record found: {result['data']['record']}"
            elif tool == "delete_file":
                new_state["phase"] = "done"
                new_state["final_response"] = f"Deleted file {result['data']['path']}."
            elif tool == "update_record":
                new_state["phase"] = "done"
                new_state["final_response"] = f"Updated record: {result['data']['record']}"
        return new_state

    return execute_action


def reflect_on_failure(state: AgentState) -> AgentState:
    action = state["current_action"]
    error = state.get("error") or {}
    retries = state.get("retry_count", 0) + 1
    notes = list(state.get("reflection_notes", []))

    if error.get("code") == "FILE_NOT_FOUND" and action["tool"] in {"read_file", "delete_file"}:
        query = _normalize_file_query(action["path"].split("/")[-1])
        notes.append(f"{action['tool']} failed because the path was missing; searching for a nearby filename instead.")
        return {
            **state,
            "retry_count": retries,
            "reflection_notes": notes,
            "current_action": {
                "tool": "search_files",
                "query": query,
                "original_tool": action["tool"],
                "destructive": False,
            },
            "phase": "retrying",
            "error": None,
        }

    if error.get("code") == "RECORD_NOT_FOUND" and action["tool"] in {"query_record", "update_record"}:
        query = action["record_id"]
        notes.append(f"{action['tool']} failed because the record id was missing; searching the table for a close match.")
        next_action: ActionPlan = {
            "tool": "search_records",
            "table": action["table"],
            "query": query,
            "original_tool": action["tool"],
            "destructive": False,
        }
        if "updates" in action:
            next_action["updates"] = action["updates"]
        return {
            **state,
            "retry_count": retries,
            "reflection_notes": notes,
            "current_action": next_action,
            "phase": "retrying",
            "error": None,
        }

    return {
        **state,
        "phase": "failed",
        "final_response": f"Action failed with {error.get('code', 'UNKNOWN_ERROR')}: {error.get('message', 'No details')}",
    }


def route_after_plan(state: AgentState) -> str:
    return "approval" if state["current_action"]["tool"] in DESTRUCTIVE_TOOLS else "execute"


def route_after_approval(state: AgentState) -> str:
    return END if state["phase"] in {"needs_human", "blocked"} else "execute"


def route_after_execute(state: AgentState) -> str:
    if state["phase"] in {"done", "needs_clarification", "failed"}:
        return END
    if state["phase"] == "retrying":
        if state["current_action"]["tool"] in DESTRUCTIVE_TOOLS and state.get("approval_decision") != "approve":
            return "approval"
        return "execute"
    if state.get("error") and state.get("retry_count", 0) < state.get("max_retries", 2):
        return "reflect"
    return END


class RecoveryAgentService:
    def __init__(self, adapter: MockMCPToolAdapter | None = None) -> None:
        self.adapter = adapter or MockMCPToolAdapter()
        self.pending_states: dict[str, AgentState] = {}
        self.graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(AgentState)
        graph.add_node("plan", plan_request)
        graph.add_node("approval", approval_gate)
        graph.add_node("execute", execute_action_factory(self.adapter))
        graph.add_node("reflect", reflect_on_failure)
        graph.set_entry_point("plan")
        graph.add_conditional_edges("plan", route_after_plan, {"approval": "approval", "execute": "execute"})
        graph.add_conditional_edges("approval", route_after_approval, {"execute": "execute", END: END})
        graph.add_conditional_edges(
            "execute",
            route_after_execute,
            {"approval": "approval", "execute": "execute", "reflect": "reflect", END: END},
        )
        graph.add_edge("reflect", "execute")
        return graph.compile()

    def run(self, user_input: str, thread_id: str = "default") -> AgentState:
        initial: AgentState = {
            "user_input": user_input,
            "thread_id": thread_id,
            "retry_count": 0,
            "max_retries": 2,
            "approval_decision": None,
        }
        result = self.graph.invoke(initial)
        self.pending_states[thread_id] = result
        return result

    def resume_approval(self, thread_id: str, decision: str) -> AgentState:
        if thread_id not in self.pending_states:
            raise KeyError(f"No pending state for thread_id={thread_id}")
        state = dict(self.pending_states[thread_id])
        state["approval_decision"] = decision
        result = self.graph.invoke(state)
        self.pending_states[thread_id] = result
        return result
