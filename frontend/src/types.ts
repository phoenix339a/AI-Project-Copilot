export type AgentEvent = {
  stage: string;
  title: string;
  content: string;
};

export type TaskItem = {
  id: string;
  title: string;
  owner: string;
  priority: string;
  acceptance_criteria: string;
};

export type RunArtifacts = {
  task_board: TaskItem[];
  exploration_result: string;
  code_draft: string;
  review_feedback: string;
  validation_report: string;
  final_report: string;
};

export type RunRecord = {
  run_id: string;
  session_id: string;
  requirement: string;
  status: string;
  review_rounds: number;
  review_approved: boolean;
  events: AgentEvent[];
  artifacts: RunArtifacts;
  error?: string | null;
};

export type SessionRecord = {
  session_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  latest_run_id?: string | null;
};

export type AuditLogRecord = {
  id?: number | null;
  session_id: string;
  run_id: string;
  agent_name: string;
  node_name: string;
  action_type: string;
  input_summary: string;
  output_summary: string;
  status: string;
  latency_ms: number;
  error_message?: string | null;
  created_at?: string | null;
};

export type CheckpointInfo = {
  session_id: string;
  backend: string;
  enabled: boolean;
  description: string;
};

export type RunCreateResponse = {
  run_id: string;
  status: string;
  record: RunRecord;
};

