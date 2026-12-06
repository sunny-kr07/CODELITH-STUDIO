import { CircleDot } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "./cx";

type EmptyStateProps = { title: string; text: string; action?: ReactNode; compact?: boolean };

export function EmptyState({ title, text, action, compact = false }: EmptyStateProps) {
  return (
    <div className={cx("cl-empty", compact && "cl-empty--compact")}>
      <div className="cl-empty__icon"><CircleDot size={20} aria-hidden="true" /></div>
      <h3 className="cl-empty__title">{title}</h3>
      <p className="cl-empty__text">{text}</p>
      {action}
    </div>
  );
}
