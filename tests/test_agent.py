from mcp_hitl_agent.agent import RecoveryAgentService


def test_reflection_recovers_file_not_found_with_search_and_retry() -> None:
    service = RecoveryAgentService()
    result = service.run("Read the onboarding guide", thread_id="read-1")
    assert result["phase"] == "done"
    assert "Welcome to the platform." in result["final_response"]
    tool_names = [item["tool"] for item in result["tool_history"]]
    assert tool_names == ["read_file", "search_files", "read_file"]
    assert any("searching for a nearby filename" in note for note in result["reflection_notes"])


def test_ambiguous_search_requests_clarification() -> None:
    service = RecoveryAgentService()
    result = service.run('Read "guide"', thread_id="read-2")
    assert result["phase"] == "needs_clarification"
    assert len(result["clarification_options"]) == 2
    assert "/docs/onboarding_guide.md" in result["clarification_options"]
    assert "/docs/admin_guide.md" in result["clarification_options"]


def test_delete_requires_human_approval_before_execution() -> None:
    service = RecoveryAgentService()
    first = service.run('Delete "onboarding guide"', thread_id="delete-1")
    assert first["phase"] == "needs_human"
    assert first["review_packet"]["tool"] == "delete_file"
    assert service.adapter.read_file("/docs/onboarding_guide.md")["success"] is True

    second = service.resume_approval(thread_id="delete-1", decision="approve")
    assert second["phase"] == "done"
    assert "Deleted file" in second["final_response"]
    assert service.adapter.read_file("/docs/onboarding_guide.md")["success"] is False


def test_update_record_requires_approval_and_can_be_rejected() -> None:
    service = RecoveryAgentService()
    first = service.run("Update user usr_001 status to suspended", thread_id="update-1")
    assert first["phase"] == "needs_human"

    second = service.resume_approval(thread_id="update-1", decision="reject")
    assert second["phase"] == "blocked"
    record = service.adapter.query_record("users", "usr_001")
    assert record["data"]["record"]["status"] == "active"
