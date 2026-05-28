import { apiClient } from "./client";
import type {
  WorkflowDetail,
  WorkflowSubmitResponse,
  WorkflowSummary,
} from "../types/workflow";

export async function fetchHealth(): Promise<{
  status: string;
  queue_depth: number;
  active_workers: number;
}> {
  const { data } = await apiClient.get("/health");
  return data;
}

export async function fetchWorkflows(): Promise<WorkflowSummary[]> {
  const { data } = await apiClient.get<WorkflowSummary[]>("/workflows/all");
  return data;
}

export async function fetchWorkflow(jobId: string): Promise<WorkflowDetail> {
  const { data } = await apiClient.get<WorkflowDetail>(`/workflow/${jobId}`);
  return data;
}

export async function submitWorkflow(
  url: string,
  workflowType: string,
): Promise<WorkflowSubmitResponse> {
  const { data } = await apiClient.post<WorkflowSubmitResponse>(
    "/workflow/submit",
    { url, workflow_type: workflowType },
  );
  return data;
}
