from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from project_agent.model_factory import get_chat_model
from project_agent.state import AgentEvent, ProjectState, TaskItem

SUPERVISOR_PROMPT = """你是 Supervisor Agent，也是项目经理 Agent。
职责：
1. 理解用户的软件项目需求。
2. 拆解任务并决定执行路径。
3. 输出给 Explorer / Developer / Reviewer / Executor 使用的全局计划。"""


def supervisor_node(state: ProjectState) -> dict:
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SUPERVISOR_PROMPT),
            ("human", "用户需求：{requirement}\n请输出任务分析、执行计划和下一步决策。"),
        ]
    )
    output = (prompt | get_chat_model()).invoke({"requirement": state["requirement"]}).content
    task_board = _build_task_board(str(output))
    event = AgentEvent(stage="supervisor", title="Supervisor Agent：任务拆解与调度", content=str(output))
    return {
        "current_agent": "explorer",
        "task_plan": str(output),
        "task_board": task_board,
        "events": [*state.get("events", []), event],
        "messages": [HumanMessage(content=str(output))],
    }


def _build_task_board(output: str) -> list[TaskItem]:
    defaults = [
        ("需求探索与范围定义", "Explorer Agent", "P0"),
        ("技术方案与代码草案", "Developer Agent", "P0"),
        ("质量审查与风险反馈", "Reviewer Agent", "P1"),
        ("验证计划与项目报告", "Executor Agent", "P1"),
    ]
    lines = [line for line in output.splitlines() if line.strip()]
    return [
        TaskItem(
            id=f"TASK-{index + 1}",
            title=title,
            owner=owner,
            priority=priority,
            acceptance_criteria=lines[index][:120] if index < len(lines) else f"完成{title}",
        )
        for index, (title, owner, priority) in enumerate(defaults)
    ]
