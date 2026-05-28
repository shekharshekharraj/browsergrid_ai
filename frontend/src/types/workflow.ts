export type WorkflowStatus = "queued" | "processing" | "completed" | "failed";

export interface WorkflowSummary {
  job_id: string;
  status: WorkflowStatus;
  url: string;
  workflow_type: string;
  created_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
}

export interface WorkflowNode {
  name: string;
  status: "pending" | "in_progress" | "completed" | "failed";
}

export interface FailureAnalysis {
  job_id: string;
  root_cause: string;
  what_happened: string;
  suggested_fix: string;
  confidence_score: number;
  analyzed_at?: string;
}

export interface WorkflowDetail extends WorkflowSummary {
  error?: string;
  nodes: WorkflowNode[];
  result?: {
    page_title: string;
    page_content: string;
  };
  failure_analysis?: FailureAnalysis;
}

export interface WorkflowSubmitResponse {
  job_id: string;
  status: string;
  workflow_type: string;
  url: string;
}
