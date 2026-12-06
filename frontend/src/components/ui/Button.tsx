import type { ComponentProps } from "react";
import { Link } from "react-router-dom";
import { cx } from "./cx";

type ButtonLinkProps = ComponentProps<typeof Link> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md";
};

/** A real link (so it can open in a new tab) that looks like a Button. Use for navigation, not actions. */
export function ButtonLink({ variant = "secondary", size = "md", className, ...rest }: ButtonLinkProps) {
  return <Link className={cx("cl-btn", `cl-btn--${variant}`, size === "sm" && "cl-btn--sm", className)} {...rest} />;
}

type ButtonProps = ComponentProps<"button"> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md";
  loading?: boolean;
};

/** Defaults to type="button" so it never submits a form by accident; pass type="submit" explicitly. */
export function Button({ variant = "secondary", size = "md", loading = false, type = "button", className, disabled, children, ...rest }: ButtonProps) {
  return (
    <button
      type={type}
      className={cx("cl-btn", `cl-btn--${variant}`, size === "sm" && "cl-btn--sm", className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading && <span className="cl-spinner" aria-hidden="true" />}
      {children}
    </button>
  );
}

type IconButtonProps = Omit<ComponentProps<"button">, "aria-label"> & {
  /** Required accessible name, because an icon alone is not announced. */
  label: string;
};

export function IconButton({ label, type = "button", className, children, ...rest }: IconButtonProps) {
  return (
    <button type={type} aria-label={label} title={label} className={cx("cl-icon-btn", className)} {...rest}>
      {children}
    </button>
  );
}
