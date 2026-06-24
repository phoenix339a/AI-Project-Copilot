"""LangGraph 5 Agent 工作流。

执行顺序为 Supervisor -> Explorer -> Developer -> Reviewer -> Executor。
当 Reviewer 未通过时会回到 Developer 自动修订，直到通过或达到最大审查轮数。
"""

from __future__ import annotations

import time
from collections.abc import Callable
from uuid import uuid4

from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph

from project_agent.agents.developer import developer_node
from project_agent.agents.executor import executor_node
from project_agent.agents.explorer import explorer_node
from project_agent.agents.reviewer import reviewer_node, route_after_reviewer
from project_agent.agents.supervisor import supervisor_node
from project_agent.config import get_settings
from project_agent.state import AuditLogRecord, ProjectState, RunArtifacts, RunRecord
from project_agent.storage.audit_store import audit_store

ProgressCallback = Callable[[RunRecord], None]


def audited_node(node_name: str, agent_name: str, fn):
    """给每个 Agent 节点统一包一层审计日志，记录耗时、状态和错误信息。"""

    def wrapper(state: ProjectState) -> dict:
        started = time.perf_counter()
        try:
            result = fn(state)
            latency = int((time.perf_counter() - started) * 1000)
            audit_store.log(
                AuditLogRecord(
                    session_id=state["session_id"],
                    run_id=state["run_id"],
                    agent_name=agent_name,
                    node_name=node_name,
                    action_type="agent_node",
                    input_summary=_summarize(state.get("requirement", "")),
                    output_summary=_summarize(str(result)),
                    status="success",
                    latency_ms=latency,
                )
            )
            return result
        except Exception as exc:
            latency = int((time.perf_counter() - started) * 1000)
            audit_store.log(
                AuditLogRecord(
                    session_id=state["session_id"],
                    run_id=state["run_id"],
                    agent_name=agent_name,
                    node_name=node_name,
                    action_type="agent_node",
                    input_summary=_summarize(state.get("requirement", "")),
                    output_summary="",
                    status="failed",
                    latency_ms=latency,
                    error_message=str(exc),
                )
            )
            raise

    return wrapper


def build_graph() -> StateGraph:
    """声明 LangGraph 节点和边，体现 5 Agent 的编排关系。"""
    builder = StateGraph(ProjectState)
    builder.add_node("supervisor", audited_node("supervisor", "Supervisor Agent", supervisor_node))
    builder.add_node("explorer", audited_node("explorer", "Explorer Agent", explorer_node))
    builder.add_node("developer", audited_node("developer", "Developer Agent", developer_node))
    builder.add_node("reviewer", audited_node("reviewer", "Reviewer Agent", reviewer_node))
    builder.add_node("executor", audited_node("executor", "Executor Agent", executor_node))

    builder.add_edge(START, "supervisor")
    builder.add_edge("supervisor", "explorer")
    builder.add_edge("explorer", "developer")
    builder.add_edge("developer", "reviewer")
    builder.add_conditional_edges(
        "reviewer",
        route_after_reviewer,
        {
            "developer": "developer",
            "executor": "executor",
        },
    )
    builder.add_edge("executor", END)
    return builder


def compile_graph():
    """编译 LangGraph 工作流。

    会话和运行结果由 AppStore 写入 PostgreSQL，因此这里不再依赖外部 Checkpoint 服务。
    """
    return build_graph().compile()


def make_initial_state(session_id: str, run_id: str, requirement: str) -> ProjectState:
    settings = get_settings()
    return {
        "messages": [HumanMessage(content=requirement)],
        "session_id": session_id,
        "run_id": run_id,
        "requirement": requirement,
        "current_agent": "supervisor",
        "task_plan": "",
        "task_board": [],
        "exploration_result": "",
        "code_draft": "",
        "review_feedback": "",
        "review_approved": False,
        "retry_count": 0,
        "max_retries": settings.max_review_rounds,
        "validation_report": "",
        "final_report": "",
        "events": [],
        "task_complete": False,
        "error": None,
    }


def run_project_workflow(
    session_id: str,
    requirement: str,
    run_id: str | None = None,
    progress_callback: ProgressCallback | None = None,
) -> RunRecord:
    """执行完整 Agent 工作流，并在每个节点完成后推送一次中间结果。

    FastAPI 后台任务会传入 progress_callback，把每个 Agent 的输出保存到 AppStore。
    这样前端轮询时能实时看到时间线、任务看板、代码草案和审查意见逐步生成。
    """
    run_id = run_id or str(uuid4())
    graph = compile_graph()
    config = {
        "configurable": {"thread_id": session_id},
        # 给审查回环留出空间，同时防止模型输出异常导致无限循环。
        "recursion_limit": 20,
    }
    current_state = make_initial_state(session_id, run_id, requirement)

    try:
        _emit_progress(current_state, "running", progress_callback)
        for chunk in graph.stream(current_state, config=config, stream_mode="updates"):
            _merge_stream_chunk(current_state, chunk)
            _emit_progress(current_state, "running", progress_callback)

        record = _record_from_state(current_state, "completed")
        if progress_callback:
            progress_callback(record)
        return record
    except Exception as exc:
        record = _record_from_state(current_state, "failed", error=str(exc))
        if progress_callback:
            progress_callback(record)
        return record


def _merge_stream_chunk(current_state: ProjectState, chunk: object) -> None:
    """把 LangGraph stream 输出的节点增量合并到当前状态。"""
    if not isinstance(chunk, dict):
        return
    for update in chunk.values():
        if isinstance(update, dict):
            current_state.update(update)


def _emit_progress(state: ProjectState, status: str, progress_callback: ProgressCallback | None) -> None:
    if progress_callback:
        progress_callback(_record_from_state(state, status))


def _record_from_state(state: ProjectState, status: str, error: str | None = None) -> RunRecord:
    artifacts = RunArtifacts(
        task_board=state.get("task_board", []),
        exploration_result=state.get("exploration_result", ""),
        code_draft=state.get("code_draft", ""),
        review_feedback=state.get("review_feedback", ""),
        validation_report=state.get("validation_report", ""),
        final_report=state.get("final_report", ""),
    )
    return RunRecord(
        run_id=state["run_id"],
        session_id=state["session_id"],
        requirement=state["requirement"],
        status=status,
        review_rounds=state.get("retry_count", 0),
        review_approved=state.get("review_approved", False),
        events=state.get("events", []),
        artifacts=artifacts,
        error=error,
    )


def _summarize(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    return text[:limit]
