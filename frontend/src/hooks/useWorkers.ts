import { useQuery } from "@tanstack/react-query";
import { fetchWorkers } from "../api/workers";

export function useWorkers(refetchInterval = 10000) {
  return useQuery({
    queryKey: ["workers"],
    queryFn: fetchWorkers,
    refetchInterval,
  });
}
