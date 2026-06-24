"""LangGraph 共享状态与 API 数据模型。

5 个 Agent 通过 ProjectState 传递上下文，FastAPI 返回 RunRecord 给前端。
这些模型也是简历项目里最容易讲清楚“工程化”的部分。
"""

from typing import Annotated, Optional, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class AgentEvent(BaseModel):
    stage: str
    title: str
    content: str


class TaskItem(BaseModel):
    id: str
    title: str
    owner: str
    priority: str
    acceptance_criteria: str


class RunArtifacts(BaseModel):
    task_board: list[TaskItem] = Field(default_factory=list)
    exploration_result: str = ""
    code_draft: str = ""
    review_feedback: str = ""
    validation_report: str = ""
    final_report: str = ""


class RunRecord(BaseModel):
    run_id: str
    session_id: str
    requirement: str
    status: str
    review_rounds: int = 0
    review_approved: bool = False
    events: list[AgentEvent] = Field(default_factory=list)
    artifacts: RunArtifacts = Field(default_factory=RunArtifacts)
    error: str | None = None


class SessionRecord(BaseModel):
    session_id: str
    title: str
    created_at: str
    updated_at: str
    latest_run_id: str | None = None


class AuditLogRecord(BaseModel):
    id: int | None = None
    session_id: str
    run_id: str
    agent_name: str
    node_name: str
    action_type: str
    input_summary: str
    output_summary: str
    status: str
    latency_ms: int
    error_message: str | None = None
    created_at: str | None = None


class CheckpointInfo(BaseModel):
    session_id: str
    backend: str
    enabled: bool
    description: str


class ProjectState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    session_id: str
    run_id: str
    requirement: str
    current_agent: str
    task_plan: str
    task_board: list[TaskItem]
    exploration_result: str
    code_draft: str
    review_feedback: str
    review_approved: bool
    retry_count: int
    max_retries: int
    validation_report: str
    final_report: str
    events: list[AgentEvent]
    task_complete: bool
    error: Optional[str]

