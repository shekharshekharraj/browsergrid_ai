export type LogLevel = "INFO" | "ERROR" | "WARN";

export interface LogEntry {
  timestamp: string;
  level: LogLevel;
  service: string;
  message: string;
  job_id: string;
}
