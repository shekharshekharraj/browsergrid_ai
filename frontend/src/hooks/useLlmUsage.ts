import { useQuery } from "@tanstack/react-query";
import { fetchLlmUsageToday } from "../api/llm";

export function useLlmUsage(refetchInterval = 30000) {
  return useQuery({
    queryKey: ["llm-usage-today"],
    queryFn: fetchLlmUsageToday,
    refetchInterval,
  });
}
