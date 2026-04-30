from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from mcp_hitl_agent.agent import RecoveryAgentService


class RunRequest(BaseModel):
    user_input: str
    thread_id: str = "default"


class ApprovalRequest(BaseModel):
    thread_id: str
    decision: str


service = RecoveryAgentService()
app = FastAPI(title="MCP HITL Recovery Agent", version="0.1.0")
BASE_DIR = Path(__file__).resolve().parent
UI_DIR = BASE_DIR / "ui"
app.mount("/assets", StaticFiles(directory=UI_DIR), name="assets")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/ui")


@app.get("/ui", response_class=HTMLResponse, include_in_schema=False)
def ui() -> HTMLResponse:
    return HTMLResponse((UI_DIR / "index.html").read_text(encoding="utf-8"))


@app.post("/agent/run")
def run_agent(request: RunRequest) -> dict:
    return service.run(user_input=request.user_input, thread_id=request.thread_id)


@app.post("/agent/approval")
def approval(request: ApprovalRequest) -> dict:
    try:
        return service.resume_approval(thread_id=request.thread_id, decision=request.decision)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/agent/state/{thread_id}")
def get_state(thread_id: str) -> dict:
    state = service.pending_states.get(thread_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"No state for thread_id={thread_id}")
    return state


@app.get("/agent/examples")
def examples() -> list[dict[str, str]]:
    return [
        {"label": "Read missing file with recovery", "prompt": "Read the onboarding guide"},
        {"label": "Ambiguous file request", "prompt": 'Read "guide"'},
        {"label": "Delete file with approval", "prompt": 'Delete "onboarding guide"'},
        {"label": "Update user with approval", "prompt": "Update user usr_001 status to suspended"},
        {"label": "Query missing user with record search", "prompt": "Show user usr_00"},
    ]
