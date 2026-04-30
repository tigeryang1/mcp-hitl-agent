from fastapi.testclient import TestClient

from mcp_hitl_agent.api import app


client = TestClient(app)


def test_ui_route_serves_console() -> None:
    response = client.get("/ui")
    assert response.status_code == 200
    assert "MCP HITL Recovery Agent Console" in response.text


def test_run_endpoint_executes_agent() -> None:
    response = client.post("/agent/run", json={"thread_id": "api-run-1", "user_input": "Read the onboarding guide"})
    assert response.status_code == 200
    body = response.json()
    assert body["phase"] == "done"
    assert "Welcome to the platform." in body["final_response"]


def test_approval_endpoint_resumes_pending_action() -> None:
    first = client.post("/agent/run", json={"thread_id": "api-delete-1", "user_input": 'Delete "onboarding guide"'})
    assert first.status_code == 200
    assert first.json()["phase"] == "needs_human"

    second = client.post("/agent/approval", json={"thread_id": "api-delete-1", "decision": "approve"})
    assert second.status_code == 200
    assert second.json()["phase"] == "done"
    assert "Deleted file" in second.json()["final_response"]
