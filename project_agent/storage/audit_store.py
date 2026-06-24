"""PostgreSQL 操作审计日志。

如果 PostgreSQL 不可用，审计日志会降级到内存列表，保证本地演示和测试不被数据库阻塞。
"""

from __future__ import annotations

from datetime import datetime, timezone
from itertools import count

from project_agent.config import Settings, get_settings
from project_agent.state import AuditLogRecord


class AuditStore:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._memory: list[AuditLogRecord] = []
        self._ids = count(1)
        self._postgres_available: bool | None = None

    @property
    def backend(self) -> str:
        return "postgresql" if self._is_postgres_available() else "memory"

    def log(self, record: AuditLogRecord) -> AuditLogRecord:
        record = record.model_copy(
            update={
                "id": record.id or next(self._ids),
                "created_at": record.created_at or datetime.now(timezone.utc).isoformat(),
            }
        )
        if self._is_postgres_available():
            try:
                self._insert_postgres(record)
                return record
            except Exception:
                self._postgres_available = False
        self._memory.append(record)
        return record

    def list_logs(self, session_id: str | None = None, limit: int = 100) -> list[AuditLogRecord]:
        if self._is_postgres_available():
            try:
                return self._list_postgres(session_id=session_id, limit=limit)
            except Exception:
                self._postgres_available = False
        logs = self._memory
        if session_id:
            logs = [item for item in logs if item.session_id == session_id]
        return logs[-limit:]

    def _is_postgres_available(self) -> bool:
        if self._postgres_available is not None:
            return self._postgres_available
        try:
            import psycopg

            with psycopg.connect(self._connection_url(), connect_timeout=1) as conn:
                with conn.cursor() as cur:
                    cur.execute("select 1")
            self._postgres_available = True
        except Exception:
            self._postgres_available = False
        return self._postgres_available

    def _connection_url(self) -> str:
        return self.settings.database_url.replace("postgresql+psycopg://", "postgresql://")

    def _ensure_table(self, conn) -> None:
        table = self.settings.audit_table
        with conn.cursor() as cur:
            cur.execute(
                f"""
                create table if not exists {table} (
                    id bigserial primary key,
                    session_id text not null,
                    run_id text not null,
                    agent_name text not null,
                    node_name text not null,
                    action_type text not null,
                    input_summary text not null,
                    output_summary text not null,
                    status text not null,
                    latency_ms integer not null,
                    error_message text,
                    created_at timestamptz not null default now()
                )
                """
            )
            conn.commit()

    def _insert_postgres(self, record: AuditLogRecord) -> None:
        import psycopg

        table = self.settings.audit_table
        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_table(conn)
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    insert into {table}
                    (session_id, run_id, agent_name, node_name, action_type, input_summary,
                     output_summary, status, latency_ms, error_message)
                    values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        record.session_id,
                        record.run_id,
                        record.agent_name,
                        record.node_name,
                        record.action_type,
                        record.input_summary,
                        record.output_summary,
                        record.status,
                        record.latency_ms,
                        record.error_message,
                    ),
                )
            conn.commit()

    def _list_postgres(self, session_id: str | None, limit: int) -> list[AuditLogRecord]:
        import psycopg

        table = self.settings.audit_table
        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_table(conn)
            with conn.cursor() as cur:
                if session_id:
                    cur.execute(
                        f"""
                        select id, session_id, run_id, agent_name, node_name, action_type,
                               input_summary, output_summary, status, latency_ms, error_message,
                               created_at::text
                        from {table}
                        where session_id = %s
                        order by id desc
                        limit %s
                        """,
                        (session_id, limit),
                    )
                else:
                    cur.execute(
                        f"""
                        select id, session_id, run_id, agent_name, node_name, action_type,
                               input_summary, output_summary, status, latency_ms, error_message,
                               created_at::text
                        from {table}
                        order by id desc
                        limit %s
                        """,
                        (limit,),
                    )
                rows = cur.fetchall()
        return [
            AuditLogRecord(
                id=row[0],
                session_id=row[1],
                run_id=row[2],
                agent_name=row[3],
                node_name=row[4],
                action_type=row[5],
                input_summary=row[6],
                output_summary=row[7],
                status=row[8],
                latency_ms=row[9],
                error_message=row[10],
                created_at=row[11],
            )
            for row in reversed(rows)
        ]


audit_store = AuditStore()

