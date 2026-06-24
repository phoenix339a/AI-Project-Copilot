import type { AuditLogRecord, CheckpointInfo, RunCreateResponse, RunRecord, SessionRecord } from "./types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {})
    },
    ...init
  });

  if (!response.ok) {
    throw new Error(await response.text());
  }

  return response.json() as Promise<T>;
}

export function createSession(title?: string) {
  return request<SessionRecord>("/api/sessions", {
    method: "POST",
    body: JSON.stringify({ title })
  });
}

export function listSessions() {
  return request<SessionRecord[]>("/api/sessions");
}

export function createRun(sessionId: string, requirement: string) {
  return request<RunCreateResponse>(`/api/sessions/${sessionId}/runs`, {
    method: "POST",
    body: JSON.stringify({ requirement })
  });
}

export function getRun(runId: string) {
  return request<RunRecord>(`/api/runs/${runId}`);
}

export function getCheckpoint(sessionId: string) {
  return request<CheckpointInfo>(`/api/sessions/${sessionId}/checkpoints`);
}

export function deleteSession(sessionId: string) {
  return request<{ deleted: boolean }>(`/api/sessions/${sessionId}`, {
    method: "DELETE"
  });
}

export function listAuditLogs(sessionId?: string) {
  const query = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
  return request<{ backend: string; logs: AuditLogRecord[] }>(`/api/audit-logs${query}`);
}
