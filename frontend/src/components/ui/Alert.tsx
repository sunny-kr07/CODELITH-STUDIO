import { CheckCircle2, CircleDot, X } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "./cx";
import { IconButton } from "./Button";

export type AlertTone = "info" | "success" | "warning" | "danger";

type AlertProps = {
  tone?: AlertTone;
  title?: string;
  children: ReactNode;
  onDismiss?: () => void;
  className?: string;
};

export function Alert({ tone = "info", title, children, onDismiss, className }: AlertProps) {
  const Icon = tone === "success" ? CheckCircle2 : CircleDot;
  return (
    <div className={cx("cl-alert", `cl-alert--${tone}`, className)} role={tone === "danger" || tone === "warning" ? "alert" : "status"}>
      <Icon className="cl-alert__icon" size={18} aria-hidden="true" />
      <div className="cl-alert__body">
        {title && <strong className="cl-alert__title">{title}</strong>}
        {children}
      </div>
      {onDismiss && <IconButton label="Dismiss message" onClick={onDismiss}><X size={16} /></IconButton>}
    </div>
  );
}
