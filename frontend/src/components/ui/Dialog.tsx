import { useEffect, useId, useRef } from "react";
import type { ReactNode } from "react";
import { X } from "lucide-react";
import { IconButton } from "./Button";

type DialogProps = {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
};

/** Uses the native <dialog> element, which provides focus trapping, Escape to close and a backdrop. */
export function Dialog({ open, onClose, title, children, footer }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="cl-dialog"
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="cl-dialog__header">
        <h2 className="cl-dialog__title" id={titleId}>{title}</h2>
        <IconButton label="Close dialog" onClick={onClose}><X size={18} /></IconButton>
      </div>
      <div className="cl-dialog__body">{children}</div>
      {footer && <div className="cl-dialog__footer">{footer}</div>}
    </dialog>
  );
}
