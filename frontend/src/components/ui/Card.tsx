import type { ComponentProps, ReactNode } from "react";
import { cx } from "./cx";

type CardProps = ComponentProps<"section"> & { padded?: boolean };

export function Card({ padded = true, className, children, ...rest }: CardProps) {
  return <section className={cx("cl-card", padded && "cl-card--padded", className)} {...rest}>{children}</section>;
}

type CardHeaderProps = {
  title: string;
  description?: string;
  action?: ReactNode;
  /** Heading level to keep the page outline correct. Defaults to h2. */
  as?: "h2" | "h3";
};

export function CardHeader({ title, description, action, as: Heading = "h2" }: CardHeaderProps) {
  return (
    <div className="cl-card__header">
      <div>
        <Heading className="cl-card__title">{title}</Heading>
        {description && <p className="cl-card__description">{description}</p>}
      </div>
      {action}
    </div>
  );
}
