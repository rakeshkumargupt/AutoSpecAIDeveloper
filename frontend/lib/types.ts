// Core type definitions for ARAP frontend

export type JobStatus =
  | "CREATED"
  | "CLONING"
  | "BRANCH_SETUP"
  | "REPO_ANALYSIS"
  | "PLAN_GENERATED"
  | "WAITING_APPROVAL"
  | "APPROVED"
  | "REFINING"
  | "CODE_MODIFICATION"
  | "TEST_EXECUTION"
  | "COMMIT_PUSH"
  | "PR_CREATED"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED"
  | "REJECTED"
  | "TIMED_OUT"
  | "TEST_FAILED";

export type TestMode = "NEW" | "EXISTING" | "SKIP";

export type RiskLevel = "low" | "medium" | "high";

export type FileAction = "CREATE" | "MODIFY" | "DELETE";

export interface JobCreateRequest {
  user_name: string;
  email: string;
  repo_url: string;
  branch: string;
  task_description: string;
  test_mode: TestMode;
  commit_message: string;
  pat_token: string;
}

export interface StepInfo {
  step_number: number;
  label: string;
  status: "pending" | "running" | "success" | "failed" | "skipped";
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
  details: string | null;
  error: string | null;
}

export interface JobResponse {
  job_id: string;
  status: JobStatus;
  created_at: string;
  updated_at: string;
  user_name: string;
  email: string;
  repo_url: string;
  branch: string;
  task_description: string;
  test_mode: TestMode;
  commit_message: string;
  steps: StepInfo[];
  pr_url?: string;
  error_message?: string;
}

export interface EditPair {
  old_text: string;
  new_text: string;
}

export interface PlanStep {
  file_path: string;
  action: FileAction;
  description: string;
  reasoning: string;
  content?: string; // For CREATE operations
  diff?: string; // For MODIFY operations (legacy)
  edits?: EditPair[]; // For MODIFY operations (preferred — search/replace)
}

export interface Plan {
  summary?: string | null;
  steps?: PlanStep[] | null;
  estimated_files_changed?: number | null;
  languages_detected?: string[] | null;
  risk_level?: RiskLevel | null;
}

export interface LogEntry {
  timestamp: string;
  level: "INFO" | "WARNING" | "ERROR" | "DEBUG";
  message: string;
  step?: string;
}

export interface ApprovalRequest {
  approved: boolean;
  feedback?: string;
}

export interface RefineRequest {
  additional_instructions: string;
}

export interface SSEEvent {
  type: "log" | "step_change" | "job_complete" | "heartbeat";
  data: any;
}
