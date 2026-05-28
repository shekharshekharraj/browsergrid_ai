import { apiClient } from "./client";
import type { WorkerInfo } from "../types/worker";

export async function fetchWorkers(): Promise<WorkerInfo[]> {
  const { data } = await apiClient.get<WorkerInfo[]>("/workers");
  return data;
}
