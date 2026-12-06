import { cx } from "./cx";
import { statusTone } from "./statusTone";

/** The status text is always shown, so meaning never depends on color alone. */
export function StatusBadge({ status, className }: { status: string; className?: string }) {
  return (
    <span className={cx("cl-badge", `cl-badge--${statusTone(status)}`, className)}>
      <span className="cl-badge__dot" aria-hidden="true" />
      {status}
    </span>
  );
}
