import { apiClient } from "./client";

export interface LlmUsageToday {
  total_calls: number;
  flash_calls: number;
  pro_calls: number;
  total_cost_usd: number;
  avg_latency_ms: number;
}

export async function fetchLlmUsageToday(): Promise<LlmUsageToday> {
  const { data } = await apiClient.get<LlmUsageToday>("/llm/usage/today");
  return data;
}
