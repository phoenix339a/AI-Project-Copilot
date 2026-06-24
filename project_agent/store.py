"""会话与运行记录存储。

正式环境优先使用 PostgreSQL 持久化 session/run/artifacts；PostgreSQL 不可用时降级到内存，
保证本地演示不会因为数据库故障完全不可用。
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
from uuid import uuid4

from project_agent.config import Settings, get_settings
from project_agent.state import RunRecord, SessionRecord


class AppStore:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._sessions: dict[str, SessionRecord] = {}
        self._runs: dict[str, RunRecord] = {}
        self._lock = Lock()
        self._postgres_available: bool | None = None

    @property
    def backend(self) -> str:
        return "postgresql" if self._is_postgres_available() else "memory"

    def create_session(self, title: str | None = None) -> SessionRecord:
        now = datetime.now(timezone.utc).isoformat()
        session = SessionRecord(
            session_id=str(uuid4()),
            title=title or "新的项目会话",
            created_at=now,
            updated_at=now,
        )
        if self._is_postgres_available():
            try:
                self._insert_session_postgres(session)
                return session
            except Exception:
                self._postgres_available = False
        with self._lock:
            self._sessions[session.session_id] = session
        return session

    def list_sessions(self) -> list[SessionRecord]:
        if self._is_postgres_available():
            try:
                return self._list_sessions_postgres()
            except Exception:
                self._postgres_available = False
        with self._lock:
            return list(self._sessions.values())[-50:]

    def get_session(self, session_id: str) -> SessionRecord | None:
        if self._is_postgres_available():
            try:
                return self._get_session_postgres(session_id)
            except Exception:
                self._postgres_available = False
        with self._lock:
            return self._sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        if self._is_postgres_available():
            try:
                return self._delete_session_postgres(session_id)
            except Exception:
                self._postgres_available = False
        with self._lock:
            existed = session_id in self._sessions
            self._sessions.pop(session_id, None)
            for run_id in [run_id for run_id, run in self._runs.items() if run.session_id == session_id]:
                self._runs.pop(run_id, None)
            return existed

    def save_run(self, record: RunRecord) -> RunRecord:
        if self._is_postgres_available():
            try:
                self._upsert_run_postgres(record)
                return record
            except Exception:
                self._postgres_available = False
        with self._lock:
            self._runs[record.run_id] = record
            session = self._sessions.get(record.session_id)
            if session:
                self._sessions[record.session_id] = session.model_copy(
                    update={
                        "latest_run_id": record.run_id,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
        return record

    def get_run(self, run_id: str) -> RunRecord | None:
        if self._is_postgres_available():
            try:
                return self._get_run_postgres(run_id)
            except Exception:
                self._postgres_available = False
        with self._lock:
            return self._runs.get(run_id)

    def _is_postgres_available(self) -> bool:
        if self._postgres_available is not None:
            return self._postgres_available
        try:
            import psycopg

            with psycopg.connect(self._connection_url(), connect_timeout=1) as conn:
                self._ensure_tables(conn)
            self._postgres_available = True
        except Exception:
            self._postgres_available = False
        return self._postgres_available

    def _connection_url(self) -> str:
        return self.settings.database_url.replace("postgresql+psycopg://", "postgresql://")

    def _ensure_tables(self, conn) -> None:
        with conn.cursor() as cur:
            cur.execute(
                """
                create table if not exists project_sessions (
                    session_id text primary key,
                    title text not null,
                    created_at timestamptz not null,
                    updated_at timestamptz not null,
                    latest_run_id text
                )
                """
            )
            cur.execute(
                """
                create table if not exists project_runs (
                    run_id text primary key,
                    session_id text not null references project_sessions(session_id) on delete cascade,
                    requirement text not null,
                    status text not null,
                    review_rounds integer not null default 0,
                    review_approved boolean not null default false,
                    events jsonb not null default '[]'::jsonb,
                    artifacts jsonb not null default '{}'::jsonb,
                    error text,
                    created_at timestamptz not null default now(),
                    updated_at timestamptz not null default now()
                )
                """
            )
            cur.execute("create index if not exists idx_project_runs_session_id on project_runs(session_id)")
            cur.execute("create index if not exists idx_project_runs_updated_at on project_runs(updated_at)")
        conn.commit()

    def _insert_session_postgres(self, session: SessionRecord) -> None:
        import psycopg

        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    insert into project_sessions
                    (session_id, title, created_at, updated_at, latest_run_id)
                    values (%s, %s, %s, %s, %s)
                    """,
                    (session.session_id, session.title, session.created_at, session.updated_at, session.latest_run_id),
                )
            conn.commit()

    def _list_sessions_postgres(self) -> list[SessionRecord]:
        import psycopg

        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    select session_id, title, created_at::text, updated_at::text, latest_run_id
                    from project_sessions
                    order by updated_at desc
                    limit 50
                    """
                )
                rows = cur.fetchall()
        return [
            SessionRecord(
                session_id=row[0],
                title=row[1],
                created_at=row[2],
                updated_at=row[3],
                latest_run_id=row[4],
            )
            for row in reversed(rows)
        ]

    def _get_session_postgres(self, session_id: str) -> SessionRecord | None:
        import psycopg

        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    select session_id, title, created_at::text, updated_at::text, latest_run_id
                    from project_sessions
                    where session_id = %s
                    """,
                    (session_id,),
                )
                row = cur.fetchone()
        if row is None:
            return None
        return SessionRecord(
            session_id=row[0],
            title=row[1],
            created_at=row[2],
            updated_at=row[3],
            latest_run_id=row[4],
        )

    def _delete_session_postgres(self, session_id: str) -> bool:
        import psycopg

        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute("delete from project_sessions where session_id = %s", (session_id,))
                deleted = cur.rowcount > 0
            conn.commit()
        return deleted

    def _upsert_run_postgres(self, record: RunRecord) -> None:
        import psycopg
        from psycopg.types.json import Jsonb

        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    insert into project_runs
                    (run_id, session_id, requirement, status, review_rounds, review_approved,
                     events, artifacts, error)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    on conflict (run_id) do update set
                        status = excluded.status,
                        review_rounds = excluded.review_rounds,
                        review_approved = excluded.review_approved,
                        events = excluded.events,
                        artifacts = excluded.artifacts,
                        error = excluded.error,
                        updated_at = now()
                    """,
                    (
                        record.run_id,
                        record.session_id,
                        record.requirement,
                        record.status,
                        record.review_rounds,
                        record.review_approved,
                        Jsonb([event.model_dump() for event in record.events]),
                        Jsonb(record.artifacts.model_dump()),
                        record.error,
                    ),
                )
                cur.execute(
                    """
                    update project_sessions
                    set latest_run_id = %s, updated_at = now()
                    where session_id = %s
                    """,
                    (record.run_id, record.session_id),
                )
            conn.commit()

    def _get_run_postgres(self, run_id: str) -> RunRecord | None:
        import psycopg

        with psycopg.connect(self._connection_url(), connect_timeout=2) as conn:
            self._ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    select run_id, session_id, requirement, status, review_rounds,
                           review_approved, events, artifacts, error
                    from project_runs
                    where run_id = %s
                    """,
                    (run_id,),
                )
                row = cur.fetchone()
        if row is None:
            return None
        return RunRecord(
            run_id=row[0],
            session_id=row[1],
            requirement=row[2],
            status=row[3],
            review_rounds=row[4],
            review_approved=row[5],
            events=row[6],
            artifacts=row[7],
            error=row[8],
        )


app_store = AppStore()
