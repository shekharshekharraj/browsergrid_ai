import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchHealth,
  fetchWorkflow,
  fetchWorkflows,
  submitWorkflow,
} from "../api/workflows";

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    refetchInterval: 10000,
  });
}

export function useWorkflows(refetchInterval = 5000) {
  return useQuery({
    queryKey: ["workflows"],
    queryFn: fetchWorkflows,
    refetchInterval,
  });
}

export function useWorkflow(jobId: string | null) {
  return useQuery({
    queryKey: ["workflow", jobId],
    queryFn: () => fetchWorkflow(jobId!),
    enabled: Boolean(jobId),
    refetchInterval: 5000,
  });
}

export function useSubmitWorkflow() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      url,
      workflowType,
    }: {
      url: string;
      workflowType: string;
    }) => submitWorkflow(url, workflowType),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });
}
