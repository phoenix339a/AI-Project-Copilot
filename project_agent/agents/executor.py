from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from project_agent.model_factory import get_chat_model
from project_agent.state import AgentEvent, ProjectState

EXECUTOR_PROMPT = """你是 Executor Agent，负责验证计划和最终报告。
Web v1 不执行危险命令，只生成测试计划、验证步骤、项目报告和结论。"""


def executor_node(state: ProjectState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", EXECUTOR_PROMPT),
            (
                "human",
                "需求：{requirement}\n\n任务：{tasks}\n\n探索：{exploration}\n\n代码草案：{code_draft}\n\n审查：{review}",
            ),
        ]
    )
    output = (prompt | get_chat_model()).invoke(
        {
            "requirement": state["requirement"],
            "tasks": [task.model_dump() for task in state.get("task_board", [])],
            "exploration": state.get("exploration_result", ""),
            "code_draft": state.get("code_draft", ""),
            "review": state.get("review_feedback", ""),
        }
    ).content
    event = AgentEvent(stage="executor", title="Executor Agent：验证报告", content=str(output))
    return {
        "validation_report": str(output),
        "final_report": str(output),
        "task_complete": True,
        "events": [*state.get("events", []), event],
        "messages": [HumanMessage(content=str(output))],
    }
