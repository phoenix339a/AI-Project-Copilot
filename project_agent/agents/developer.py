from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from project_agent.model_factory import get_chat_model
from project_agent.state import AgentEvent, ProjectState

DEVELOPER_PROMPT = """你是 Developer Agent，负责生成技术方案、接口设计、代码草案和补丁建议。
安全边界：Web v1 默认只生成草案，不直接修改本地文件。"""


def developer_node(state: ProjectState) -> dict:
    retry_count = state.get("retry_count", 0)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", DEVELOPER_PROMPT),
            (
                "human",
                "需求：{requirement}\n\n探索结果：{exploration}\n\n审查反馈：{review_feedback}\n\nretry_count={retry_count}",
            ),
        ]
    )
    output = (prompt | get_chat_model()).invoke(
        {
            "requirement": state["requirement"],
            "exploration": state.get("exploration_result", ""),
            "review_feedback": state.get("review_feedback", ""),
            "retry_count": retry_count,
        }
    ).content
    title = "Developer Agent：方案草案" if retry_count == 0 else f"Developer Agent：第 {retry_count} 轮修正"
    event = AgentEvent(stage="developer", title=title, content=str(output))
    return {
        "code_draft": str(output),
        "events": [*state.get("events", []), event],
        "messages": [HumanMessage(content=str(output))],
    }
