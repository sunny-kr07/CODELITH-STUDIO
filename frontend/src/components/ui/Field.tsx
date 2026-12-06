import { useId } from "react";
import type { ComponentProps, ReactNode } from "react";
import { cx } from "./cx";

type FieldChrome = {
  label: string;
  hint?: ReactNode;
  error?: string;
};

function useFieldIds(hint: ReactNode, error?: string) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;
  return { id, hintId, errorId, describedBy };
}

function FieldFrame({ id, label, required, hint, hintId, error, errorId, children }: FieldChrome & { id: string; required?: boolean; hintId?: string; errorId?: string; children: ReactNode }) {
  return (
    <div className="cl-field">
      <label className="cl-field__label" htmlFor={id}>
        {label}
        {required && <span className="cl-field__required" aria-hidden="true">*</span>}
      </label>
      {children}
      {hint && <span className="cl-field__hint" id={hintId}>{hint}</span>}
      {error && <span className="cl-field__error" id={errorId} role="alert">{error}</span>}
    </div>
  );
}

export function TextField({ label, hint, error, className, required, ...rest }: FieldChrome & ComponentProps<"input">) {
  const ids = useFieldIds(hint, error);
  return (
    <FieldFrame {...ids} label={label} required={required} hint={hint} error={error}>
      <input id={ids.id} className={cx("cl-input", className)} required={required} aria-invalid={error ? true : undefined} aria-describedby={ids.describedBy} {...rest} />
    </FieldFrame>
  );
}

export function SelectField({ label, hint, error, className, required, children, ...rest }: FieldChrome & ComponentProps<"select">) {
  const ids = useFieldIds(hint, error);
  return (
    <FieldFrame {...ids} label={label} required={required} hint={hint} error={error}>
      <select id={ids.id} className={cx("cl-input", className)} required={required} aria-invalid={error ? true : undefined} aria-describedby={ids.describedBy} {...rest}>
        {children}
      </select>
    </FieldFrame>
  );
}

export function TextareaField({ label, hint, error, className, required, ...rest }: FieldChrome & ComponentProps<"textarea">) {
  const ids = useFieldIds(hint, error);
  return (
    <FieldFrame {...ids} label={label} required={required} hint={hint} error={error}>
      <textarea id={ids.id} className={cx("cl-input", className)} required={required} aria-invalid={error ? true : undefined} aria-describedby={ids.describedBy} {...rest} />
    </FieldFrame>
  );
}
