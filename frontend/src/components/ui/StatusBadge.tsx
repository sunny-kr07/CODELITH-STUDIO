import { cx } from "./cx";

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

/** The status text is always shown, so meaning never depends on color alone. */
export function StatusBadge({ status, className }: { status: string; className?: string }) {
  return (
    <span className={cx("cl-badge", `cl-badge--${statusTone(status)}`, className)}>
      <span className="cl-badge__dot" aria-hidden="true" />
      {status}
    </span>
  );
}
