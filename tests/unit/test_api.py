from fastapi.testclient import TestClient

from project_agent.api.app import app


client = TestClient(app)


def test_session_run_checkpoint_and_audit_api():
    session_response = client.post("/api/sessions", json={"title": "测试会话"})
    assert session_response.status_code == 200
    session_id = session_response.json()["session_id"]

    run_response = client.post(
        f"/api/sessions/{session_id}/runs",
        json={"requirement": "开发一个 Web 版 Multi-Agent 项目管理助手"},
    )
    assert run_response.status_code == 200
    run_id = run_response.json()["run_id"]

    fetched = client.get(f"/api/runs/{run_id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "completed"

    checkpoint = client.get(f"/api/sessions/{session_id}/checkpoints")
    assert checkpoint.status_code == 200
    assert checkpoint.json()["backend"] in {"postgresql", "memory"}

    logs = client.get(f"/api/audit-logs?session_id={session_id}")
    assert logs.status_code == 200
    assert len(logs.json()["logs"]) >= 5

    deleted = client.delete(f"/api/sessions/{session_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    missing = client.get(f"/api/sessions/{session_id}")
    assert missing.status_code == 404
