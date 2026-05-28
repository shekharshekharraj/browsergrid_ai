export interface WorkerInfo {
  worker_id: string;
  status: string;
  current_job: string | null;
  jobs_completed: number;
  last_heartbeat: string;
  cpu_percent: number;
  memory_percent: number;
}
