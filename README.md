# MCP HITL Recovery Agent

Standalone LangGraph assignment project that demonstrates:

- MCP-backed mock filesystem and database tools
- tool failure recovery with a reflection and retry loop
- a human-in-the-loop gate before destructive actions
- a lightweight browser UI for running and approving workflows

## What it handles

### Tool failure recovery

If a direct tool call fails, the agent inspects the error and tries a safer alternative:

- `read_file` or `delete_file` with `FILE_NOT_FOUND`
  - agent switches to `search_files`
  - if one match is found, it retries the original action with the resolved path
  - if multiple matches are found, it asks for clarification
- `query_record` or `update_record` with `RECORD_NOT_FOUND`
  - agent switches to `search_records`
  - if one match is found, it retries with the resolved record id

### HITL gate

Before destructive actions, the graph pauses and returns a review packet instead of executing:

- `delete_file`
- `update_record`

The caller must resume with either `approve` or `reject`.

## Project layout

```text
mcp-hitl-agent/
  src/mcp_hitl_agent/
    agent.py
    mcp_server.py
    mock_data.py
    models.py
    tools.py
  tests/
```

## Install

```powershell
cd C:\Users\tiger\project\mcp-hitl-agent
C:\Users\tiger\project\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Run tests

```powershell
cd C:\Users\tiger\project\mcp-hitl-agent
C:\Users\tiger\project\.venv\Scripts\python.exe -m pytest
```

## Run the UI

```powershell
cd C:\Users\tiger\project\mcp-hitl-agent
C:\Users\tiger\project\.venv\Scripts\python.exe -m uvicorn mcp_hitl_agent.api:app --host 127.0.0.1 --port 8091
```

Open:

- [http://127.0.0.1:8091/ui](http://127.0.0.1:8091/ui)

The UI includes:

- prompt runner with example scenarios
- live state and tool history view
- reflection and retry trace
- approval and rejection buttons for destructive actions

## Run the mock MCP server

```powershell
cd C:\Users\tiger\project\mcp-hitl-agent
C:\Users\tiger\project\.venv\Scripts\python.exe -m mcp_hitl_agent.mcp_server
```

## Example usage

```python
from mcp_hitl_agent.agent import RecoveryAgentService

service = RecoveryAgentService()

result = service.run("Read the onboarding guide", thread_id="demo-read")
print(result["final_response"])

pending = service.run("Delete the onboarding guide", thread_id="demo-delete")
print(pending["phase"])  # needs_human
print(pending["review_packet"])

approved = service.resume_approval(thread_id="demo-delete", decision="approve")
print(approved["final_response"])
```

## Tradeoffs

- The planner is deterministic and regex-based rather than LLM-driven. That keeps the assignment runnable without external model dependencies, but it is narrower than a production natural-language agent.
- The MCP server and tool adapter are in-process mock implementations. They are enough to prove graph logic, retries, and HITL behavior, but they do not model network transport failures or persistent storage.
