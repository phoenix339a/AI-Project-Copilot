from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from project_agent.model_factory import get_chat_model
from project_agent.state import AgentEvent, ProjectState

REVIEWER_PROMPT = """你是 Reviewer Agent，负责质量审查。
请从正确性、安全性、边界条件、可维护性、测试覆盖角度审查 Developer 输出。
通过时以 **审查通过** 开头；不通过时以 **审查不通过** 开头。"""


def reviewer_node(state: ProjectState) -> dict:
    retry_count = state.get("retry_count", 0)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", REVIEWER_PROMPT),
            ("human", "需求：{requirement}\n\n开发草案：{code_draft}\n\nretry_count={retry_count}"),
        ]
    )
    output = (prompt | get_chat_model()).invoke(
        {
            "requirement": state["requirement"],
            "code_draft": state.get("code_draft", ""),
            "retry_count": retry_count,
        }
    ).content
    approved = "审查通过" in str(output)
    next_retry = retry_count if approved else retry_count + 1
    event = AgentEvent(stage="reviewer", title="Reviewer Agent：质量审查", content=str(output))
    return {
        "review_feedback": str(output),
        "review_approved": approved,
        "retry_count": next_retry,
        "events": [*state.get("events", []), event],
        "messages": [HumanMessage(content=str(output))],
    }


def route_after_reviewer(state: ProjectState) -> str:
    if state.get("review_approved"):
        return "executor"
    if state.get("retry_count", 0) < state.get("max_retries", 3):
        return "developer"
    return "executor"
