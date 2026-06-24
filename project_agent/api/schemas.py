from pydantic import BaseModel, Field

from project_agent.state import AuditLogRecord, CheckpointInfo, RunArtifacts, RunRecord, SessionRecord


class SessionCreateRequest(BaseModel):
    title: str | None = None


class RunCreateRequest(BaseModel):
    requirement: str = Field(..., min_length=6)


class RunCreateResponse(BaseModel):
    run_id: str
    status: str
    record: RunRecord


class ArtifactResponse(RunArtifacts):
    pass


class AuditLogResponse(BaseModel):
    backend: str
    logs: list[AuditLogRecord]


class CheckpointResponse(CheckpointInfo):
    pass


SessionResponse = SessionRecord

