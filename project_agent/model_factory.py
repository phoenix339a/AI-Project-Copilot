"""LangChain 模型工厂。

真实模式使用 OpenAI 兼容接口，可接入 DeepSeek；Mock 模式用于无 Key 演示和自动化测试。
"""

from __future__ import annotations

from threading import Lock

from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from project_agent.config import get_settings

_chat_model: BaseChatModel | None = None
_lock = Lock()


class MockProjectChatModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "mock-project-agent-model"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        text = "\n".join(str(message.content) for message in messages)
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self._response_for(text)))])

    def _response_for(self, text: str) -> str:
        if "你是 Supervisor Agent" in text:
            return (
                "任务分析：用户需要将软件需求转化为可交付项目方案。\n"
                "执行计划：Explorer 分析需求，Developer 生成方案，Reviewer 审查质量，Executor 输出验证报告。\n"
                "决策：explore\n"
            )
        if "你是 Explorer Agent" in text:
            return (
                "需求探索结果：\n"
                "- 核心目标：把自然语言需求转化为项目任务、开发草案、审查意见和验证报告。\n"
                "- 关键约束：Web 端默认不执行危险命令，不直接修改本地文件。\n"
                "- 风险点：需求过宽、验收标准不清、测试范围遗漏。"
            )
        if "你是 Developer Agent" in text:
            return (
                "```python\n"
                "@router.post('/api/sessions/{session_id}/runs')\n"
                "def create_run(session_id: str, payload: RunCreateRequest) -> RunCreateResponse:\n"
                "    record = workflow.run(session_id=session_id, requirement=payload.requirement)\n"
                "    return RunCreateResponse(run_id=record.run_id, status=record.status, record=record)\n"
                "```\n\n"
                "方案草案：使用 FastAPI 暴露会话、运行、持久化状态、审计日志接口；"
                "React 控制台展示 Agent 时间线、任务拆解、代码草案、审查意见和最终报告；"
                "PostgreSQL 保存会话、运行结果和 Agent 审计日志。"
            )
        if "你是 Reviewer Agent" in text:
            if "retry_count=0" in text:
                return (
                    "**审查不通过**\n"
                    "- 需要补充会话恢复接口的错误处理。\n"
                    "- 需要在审计日志中记录每个节点耗时。\n"
                    "- 建议 Developer 修正后再次审查。"
                )
            return (
                "**审查通过**\n"
                "开发草案已覆盖会话持久化、审计日志和 Web 控制台核心链路，安全边界清晰。"
            )
        if "你是 Executor Agent" in text:
            return (
                "# AI Project Copilot 验证报告\n\n"
                "## 验证计划\n"
                "- API：测试创建会话、删除会话、启动运行、查询结果、查看持久化状态、查看审计日志。\n"
                "- Graph：验证 Supervisor -> Explorer -> Developer -> Reviewer -> Executor 链路。\n"
                "- 持久化：PostgreSQL 用于会话恢复、运行结果保存和 Agent 操作审计。\n\n"
                "## 结论\n"
                "工作流完成，输出任务拆解、方案草案、审查意见和验证报告。"
            )
        return "阶段完成。"


def get_chat_model() -> BaseChatModel:
    global _chat_model
    settings = get_settings()
    if _chat_model is None:
        with _lock:
            if _chat_model is None:
                if settings.use_mock_llm or not settings.openai_api_key:
                    _chat_model = MockProjectChatModel()
                else:
                    _chat_model = init_chat_model(
                        settings.llm_model,
                        model_provider="openai",
                        api_key=settings.openai_api_key,
                        base_url=settings.openai_base_url,
                        timeout=60,
                        max_retries=1,
                    )
    return _chat_model
