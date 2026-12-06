// Statuses after which a run will not change again. Matches the terminal set used by the backend SSE stream.
const TERMINAL_STATUSES = ["Completed", "Rejected", "Cancelled", "Failed", "Timed Out"];

export function isActiveRun(status: string): boolean {
  return !TERMINAL_STATUSES.includes(status);
}

export function needsAttention(status: string): boolean {
  return status === "Awaiting Approval" || status === "Needs Attention";
}
