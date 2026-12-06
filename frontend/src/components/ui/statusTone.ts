export type StatusTone = "success" | "warning" | "danger" | "info" | "neutral";

const TONES: Record<string, StatusTone> = {
  completed: "success",
  approved: "success",
  passed: "success",
  succeeded: "success",
  enabled: "success",
  connected: "success",
  active: "success",

  "awaiting approval": "warning",
  "needs attention": "warning",
  repairing: "warning",
  "changes requested": "warning",

  failed: "danger",
  rejected: "danger",
  "timed out": "danger",
  error: "danger",
  denied: "danger",

  planning: "info",
  implementing: "info",
  testing: "info",
  running: "info",
  executing: "info",
};

export function statusTone(status: string): StatusTone {
  return TONES[status.trim().toLowerCase()] ?? "neutral";
}
