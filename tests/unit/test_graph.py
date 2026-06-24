from project_agent.graph import run_project_workflow


def test_project_workflow_uses_five_agents_and_review_loop():
    record = run_project_workflow(
        session_id="test-session",
        requirement="开发一个支持需求录入、任务拆解和项目报告生成的项目管理系统",
    )

    assert record.status == "completed"
    assert record.review_approved is True
    assert record.review_rounds == 1
    stages = [event.stage for event in record.events]
    assert stages == ["supervisor", "explorer", "developer", "reviewer", "developer", "reviewer", "executor"]
    assert len(record.artifacts.task_board) == 4
    assert "```python" in record.artifacts.code_draft
    assert "审查通过" in record.artifacts.review_feedback
    assert "AI Project Copilot 验证报告" in record.artifacts.final_report
