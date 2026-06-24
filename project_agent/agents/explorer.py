from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from project_agent.model_factory import get_chat_model
from project_agent.state import AgentEvent, ProjectState

EXPLORER_PROMPT = """你是 Explorer Agent，负责需求探索和项目上下文整理。
请输出：功能点、约束、风险、待确认事项。"""


def explorer_node(state: ProjectState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", EXPLORER_PROMPT),
            ("human", "用户需求：{requirement}\n\nSupervisor 计划：{task_plan}"),
        ]
    )
    output = (prompt | get_chat_model()).invoke(
        {"requirement": state["requirement"], "task_plan": state.get("task_plan", "")}
    ).content
    event = AgentEvent(stage="explorer", title="Explorer Agent：需求探索", content=str(output))
    return {
        "exploration_result": str(output),
        "events": [*state.get("events", []), event],
        "messages": [HumanMessage(content=str(output))],
    }
