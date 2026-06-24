from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from project_agent.api.schemas import (
    ArtifactResponse,
    AuditLogResponse,
    CheckpointResponse,
    RunCreateRequest,
    RunCreateResponse,
    SessionCreateRequest,
    SessionResponse,
)
from project_agent.config import get_settings
from project_agent.graph import run_project_workflow
from project_agent.state import CheckpointInfo, RunRecord
from project_agent.storage.audit_store import audit_store
from project_agent.store import app_store

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="基于 LangGraph 的 Web 版 Multi-Agent 项目管理助手",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict[str, str]:
    return {"name": settings.app_name, "docs": "/docs"}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "store_backend": app_store.backend,
        "audit_backend": audit_store.backend,
    }


@app.post("/api/sessions", response_model=SessionResponse)
def create_session(payload: SessionCreateRequest) -> SessionResponse:
    return app_store.create_session(payload.title)


@app.get("/api/sessions", response_model=list[SessionResponse])
def list_sessions() -> list[SessionResponse]:
    return app_store.list_sessions()


@app.get("/api/sessions/{session_id}", response_model=SessionResponse)
def get_session(session_id: str) -> SessionResponse:
    session = app_store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str) -> dict[str, bool]:
    deleted = app_store.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"deleted": True}


@app.post("/api/sessions/{session_id}/runs", response_model=RunCreateResponse)
def create_run(session_id: str, payload: RunCreateRequest, background_tasks: BackgroundTasks) -> RunCreateResponse:
    session = app_store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    # 真实大模型调用可能需要较长时间。这里先返回 running，后台逐步保存 Agent 中间结果。
    run_id = str(uuid4())
    record = RunRecord(run_id=run_id, session_id=session_id, requirement=payload.requirement, status="running")
    app_store.save_run(record)
    background_tasks.add_task(_run_workflow_background, session_id, run_id, payload.requirement)
    return RunCreateResponse(run_id=record.run_id, status=record.status, record=record)


@app.get("/api/runs/{run_id}", response_model=RunRecord)
def get_run(run_id: str) -> RunRecord:
    record = app_store.get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return record


@app.get("/api/artifacts/{run_id}", response_model=ArtifactResponse)
def get_artifacts(run_id: str) -> ArtifactResponse:
    record = app_store.get_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return ArtifactResponse(**record.artifacts.model_dump())


@app.get("/api/sessions/{session_id}/checkpoints", response_model=CheckpointResponse)
def get_checkpoint_info(session_id: str) -> CheckpointResponse:
    if app_store.get_session(session_id) is None:
        raise HTTPException(status_code=404, detail="Session not found")
    enabled = app_store.backend == "postgresql"
    return CheckpointResponse(
        **CheckpointInfo(
            session_id=session_id,
            backend=app_store.backend,
            enabled=enabled,
            description=(
                "PostgreSQL 会话持久化已启用，支持页面刷新和后端重启后的历史会话恢复。"
                if enabled
                else "PostgreSQL 不可用，当前降级为内存会话；后端重启后历史会话会丢失。"
            ),
        ).model_dump()
    )


@app.get("/api/audit-logs", response_model=AuditLogResponse)
def list_audit_logs(
    session_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> AuditLogResponse:
    return AuditLogResponse(backend=audit_store.backend, logs=audit_store.list_logs(session_id=session_id, limit=limit))


def _run_workflow_background(session_id: str, run_id: str, requirement: str) -> None:
    """后台执行 Agent 工作流，每个节点结束后都会刷新一次运行记录。"""
    run_project_workflow(
        session_id=session_id,
        run_id=run_id,
        requirement=requirement,
        progress_callback=app_store.save_run,
    )
