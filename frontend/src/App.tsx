import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  ClipboardList,
  Code2,
  FileSearch,
  Loader2,
  Play,
  RefreshCcw,
  ShieldCheck,
  Sparkles,
  TerminalSquare,
  Trash2
} from "lucide-react";
import {
  createRun,
  createSession,
  deleteSession,
  getCheckpoint,
  getRun,
  listAuditLogs,
  listSessions
} from "./api";
import type { AgentEvent, AuditLogRecord, CheckpointInfo, RunRecord, SessionRecord, TaskItem } from "./types";

const sampleRequirement =
  "开发一个企业内部项目管理系统，支持需求录入、任务拆解、接口设计、测试计划生成和项目报告沉淀。";

const stageIcon: Record<string, ReactNode> = {
  supervisor: <ClipboardList size={18} />,
  explorer: <FileSearch size={18} />,
  developer: <Code2 size={18} />,
  reviewer: <ShieldCheck size={18} />,
  executor: <TerminalSquare size={18} />
};

function formatTaskBoard(tasks: TaskItem[]) {
  if (tasks.length === 0) {
    return "暂无任务拆解结果";
  }

  return tasks
    .map(
      (task) =>
        `${task.id} - ${task.title}\n负责人：${task.owner}\n优先级：${task.priority}\n验收标准：${task.acceptance_criteria}`
    )
    .join("\n\n");
}

export function App() {
  const [requirement, setRequirement] = useState(sampleRequirement);
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [session, setSession] = useState<SessionRecord | null>(null);
  const [run, setRun] = useState<RunRecord | null>(null);
  const [checkpoint, setCheckpoint] = useState<CheckpointInfo | null>(null);
  const [auditBackend, setAuditBackend] = useState("memory");
  const [auditLogs, setAuditLogs] = useState<AuditLogRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("待开始");
  const [activeTab, setActiveTab] = useState<"tasks" | "explore" | "code" | "review" | "report">("tasks");

  // React 开发模式的 StrictMode 会重复执行初始化 effect。
  // 这里用 ref 保证只恢复一次会话，避免两个轮询同时更新右侧内容。
  const initializedRef = useRef(false);
  const pollVersionRef = useRef(0);
  const sessionRef = useRef<SessionRecord | null>(null);

  const events = useMemo<AgentEvent[]>(() => run?.events ?? [], [run]);
  const taskBoardText = useMemo(() => formatTaskBoard(run?.artifacts.task_board ?? []), [run]);

  useEffect(() => {
    if (initializedRef.current) return;
    initializedRef.current = true;
    initializePage();

    return () => {
      pollVersionRef.current += 1;
    };
  }, []);

  function setActiveSession(nextSession: SessionRecord | null) {
    sessionRef.current = nextSession;
    setSession(nextSession);
  }

  async function initializePage() {
    try {
      const result = await listSessions();
      setSessions(result);
      await restoreSession(result[result.length - 1] ?? null);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "初始化页面失败，请确认 FastAPI 后端已启动");
    }
  }

  async function reloadSessionList() {
    const result = await listSessions();
    setSessions(result);

    const currentSessionId = sessionRef.current?.session_id;
    if (currentSessionId) {
      const freshCurrentSession = result.find((item) => item.session_id === currentSessionId) ?? null;
      if (freshCurrentSession) {
        setActiveSession(freshCurrentSession);
      }
    }

    return result;
  }

  async function restoreSession(nextSession: SessionRecord | null) {
    pollVersionRef.current += 1;
    const restoreVersion = pollVersionRef.current;
    setActiveSession(nextSession);

    if (!nextSession) {
      setRun(null);
      setCheckpoint(null);
      setAuditLogs([]);
      setStatus("暂无会话");
      return;
    }

    await refreshCheckpoint(nextSession.session_id);
    await refreshAuditLogs(nextSession.session_id);

    if (restoreVersion !== pollVersionRef.current) return;

    if (!nextSession.latest_run_id) {
      setRun(null);
      setStatus(`已恢复会话：${nextSession.session_id}`);
      return;
    }

    try {
      const latestRun = await getRun(nextSession.latest_run_id);
      if (restoreVersion !== pollVersionRef.current) return;

      setRun(latestRun);
      setRequirement(latestRun.requirement);
      setStatus(
        latestRun.status === "running"
          ? `已恢复正在执行的任务：${latestRun.run_id}`
          : `已恢复历史任务：${latestRun.run_id}`
      );

      if (latestRun.status === "running") {
        pollRun(nextSession.session_id, latestRun.run_id, restoreVersion);
      }
    } catch {
      if (restoreVersion !== pollVersionRef.current) return;
      setRun(null);
      setStatus("已恢复会话，但该会话关联的历史运行记录不存在。可以重新启动 Agent 工作流。");
    }
  }

  async function handleCreateSession() {
    setLoading(true);
    try {
      pollVersionRef.current += 1;
      const created = await createSession("项目需求会话");
      setSessions((items) => [...items, created]);
      setRun(null);
      setStatus(`已创建会话：${created.session_id}`);
      await restoreSession(created);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "创建会话失败");
    } finally {
      setLoading(false);
    }
  }

  async function handleDeleteSession() {
    if (!session || loading) return;
    setLoading(true);
    try {
      pollVersionRef.current += 1;
      await deleteSession(session.session_id);
      setRun(null);
      setCheckpoint(null);
      setAuditLogs([]);
      setStatus(`已删除会话：${session.session_id}`);

      const result = await listSessions();
      setSessions(result);
      await restoreSession(result[result.length - 1] ?? null);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "删除会话失败");
    } finally {
      setLoading(false);
    }
  }

  async function handleRun() {
    setLoading(true);
    try {
      pollVersionRef.current += 1;
      const runVersion = pollVersionRef.current;

      const activeSession = sessionRef.current ?? (await createSession("项目需求会话"));
      setActiveSession(activeSession);
      setSessions((items) =>
        items.some((item) => item.session_id === activeSession.session_id) ? items : [...items, activeSession]
      );

      setStatus("Agent 工作流已提交，后台执行中");
      const result = await createRun(activeSession.session_id, requirement);
      if (runVersion !== pollVersionRef.current) return;

      setRun(result.record);
      const completed = await waitForRun(result.run_id, activeSession.session_id, runVersion);
      if (runVersion !== pollVersionRef.current) return;

      setRun(completed);
      setStatus(
        completed.status === "completed"
          ? `运行完成：${completed.run_id}`
          : `运行失败：${completed.error ?? "未知错误"}`
      );

      await reloadSessionList();
      await refreshCheckpoint(activeSession.session_id);
      await refreshAuditLogs(activeSession.session_id);
    } catch (error) {
      if (error instanceof Error && error.message === "轮询已取消") return;
      setStatus(error instanceof Error ? error.message : "运行失败");
    } finally {
      setLoading(false);
    }
  }

  async function pollRun(sessionId: string, runId: string, pollVersion: number) {
    try {
      const completed = await waitForRun(runId, sessionId, pollVersion, false);
      if (pollVersion !== pollVersionRef.current) return;

      setRun(completed);
      setStatus(
        completed.status === "completed"
          ? `运行完成：${completed.run_id}`
          : `运行失败：${completed.error ?? "未知错误"}`
      );
      await reloadSessionList();
    } catch (error) {
      if (pollVersion !== pollVersionRef.current) return;
      setStatus(error instanceof Error ? error.message : "后台任务仍在执行");
    }
  }

  async function waitForRun(runId: string, sessionId: string, pollVersion: number, updateWaitingStatus = true) {
    for (let attempt = 0; attempt < 600; attempt += 1) {
      if (pollVersion !== pollVersionRef.current) {
        throw new Error("轮询已取消");
      }

      const latest = await getRun(runId);
      if (pollVersion !== pollVersionRef.current) {
        throw new Error("轮询已取消");
      }

      setRun(latest);
      await refreshAuditLogs(sessionId);

      if (latest.status !== "running") {
        return latest;
      }

      if (updateWaitingStatus) {
        setStatus(`Agent 后台执行中，已等待 ${attempt * 2} 秒`);
      }

      await new Promise((resolve) => window.setTimeout(resolve, 2000));
    }

    throw new Error("Agent 工作流仍在后台执行，建议检查 DeepSeek 网络或切换 USE_MOCK_LLM=true 演示。");
  }

  async function refreshCheckpoint(sessionId = sessionRef.current?.session_id) {
    if (!sessionId) return;
    const result = await getCheckpoint(sessionId);
    setCheckpoint(result);
  }

  async function refreshAuditLogs(sessionId = sessionRef.current?.session_id) {
    const result = await listAuditLogs(sessionId);
    setAuditBackend(result.backend);
    setAuditLogs(result.logs);
  }

  return (
    <main className="shell">
      <section className="layout">
        <aside className="sidebar">
          <div className="brand">
            <div className="brandIcon">
              <Sparkles size={20} />
            </div>
            <div>
              <h1>AI 项目协作助手</h1>
              <p>LangGraph 5 Agent 项目管理控制台</p>
            </div>
          </div>

          <button onClick={handleCreateSession} disabled={loading}>
            <RefreshCcw size={17} />
            创建会话
          </button>

          <label htmlFor="session">当前会话</label>
          <select
            id="session"
            value={session?.session_id ?? ""}
            onChange={(event) => {
              const selected = sessions.find((item) => item.session_id === event.target.value) ?? null;
              restoreSession(selected);
            }}
          >
            <option value="">未选择会话</option>
            {sessions.map((item) => (
              <option value={item.session_id} key={item.session_id}>
                {item.title} · {item.session_id.slice(0, 8)}
              </option>
            ))}
          </select>

          <button onClick={handleDeleteSession} disabled={loading || !session}>
            <Trash2 size={17} />
            删除当前会话
          </button>

          <label htmlFor="requirement">项目需求</label>
          <textarea id="requirement" value={requirement} onChange={(event) => setRequirement(event.target.value)} />

          <button className="primary" onClick={handleRun} disabled={loading}>
            {loading ? <Loader2 className="spin" size={18} /> : <Play size={18} />}
            启动 Agent 工作流
          </button>

          <div className="status">{status}</div>

          <section className="checkpoint">
            <h2>会话持久化</h2>
            <div className="metric">
              <strong>{checkpoint?.backend ?? "unknown"}</strong>
              <span>{checkpoint?.enabled ? "已启用" : "降级模式"}</span>
            </div>
            <p>{checkpoint?.description ?? "创建会话后显示 PostgreSQL 持久化状态。"}</p>
          </section>

          <section className="audit">
            <h2>审计日志</h2>
            <div className="metric">
              <strong>{auditBackend}</strong>
              <span>{auditLogs.length} 条</span>
            </div>
            <div className="auditList">
              {auditLogs.length === 0 ? (
                <p className="empty">暂无审计日志</p>
              ) : (
                auditLogs.slice(-8).map((log) => (
                  <article className="auditItem" key={`${log.run_id}-${log.node_name}-${log.id}`}>
                    <strong>{log.agent_name}</strong>
                    <span>
                      {log.status} · {log.latency_ms}ms
                    </span>
                  </article>
                ))
              )}
            </div>
          </section>
        </aside>

        <section className="content">
          <section className="timeline">
            <h2>Agent 执行时间线</h2>
            {events.length === 0 ? (
              <div className="placeholder">启动后显示 Supervisor / Explorer / Developer / Reviewer / Executor 输出</div>
            ) : (
              events.map((event, index) => (
                <article className="event" key={`${event.stage}-${index}`}>
                  <div className="eventIcon">{stageIcon[event.stage] ?? <Sparkles size={18} />}</div>
                  <div>
                    <h3>{event.title}</h3>
                    <p>{event.content}</p>
                  </div>
                </article>
              ))
            )}
          </section>

          <section className="artifacts">
            <div className="tabs">
              <button className={activeTab === "tasks" ? "active" : ""} onClick={() => setActiveTab("tasks")}>
                任务拆解
              </button>
              <button className={activeTab === "explore" ? "active" : ""} onClick={() => setActiveTab("explore")}>
                需求探索
              </button>
              <button className={activeTab === "code" ? "active" : ""} onClick={() => setActiveTab("code")}>
                代码草案
              </button>
              <button className={activeTab === "review" ? "active" : ""} onClick={() => setActiveTab("review")}>
                审查意见
              </button>
              <button className={activeTab === "report" ? "active" : ""} onClick={() => setActiveTab("report")}>
                验证报告
              </button>
            </div>

            {activeTab === "tasks" && <pre>{taskBoardText}</pre>}
            {activeTab === "explore" && <pre>{run?.artifacts.exploration_result || "暂无需求探索结果"}</pre>}
            {activeTab === "code" && <pre>{run?.artifacts.code_draft || "暂无代码草案"}</pre>}
            {activeTab === "review" && <pre>{run?.artifacts.review_feedback || "暂无审查意见"}</pre>}
            {activeTab === "report" && <pre>{run?.artifacts.final_report || "暂无验证报告"}</pre>}
          </section>
        </section>
      </section>
    </main>
  );
}
