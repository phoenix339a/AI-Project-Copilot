from project_agent.state import AuditLogRecord
from project_agent.storage.audit_store import AuditStore


def test_audit_store_falls_back_to_memory():
    store = AuditStore()
    record = store.log(
        AuditLogRecord(
            session_id="s1",
            run_id="r1",
            agent_name="Supervisor Agent",
            node_name="supervisor",
            action_type="agent_node",
            input_summary="input",
            output_summary="output",
            status="success",
            latency_ms=12,
        )
    )

    assert record.id is not None
    assert store.list_logs(session_id="s1")

