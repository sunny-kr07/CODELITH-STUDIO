import type { ReactNode } from "react";
import { Link } from "react-router-dom";

type MetricProps = {
  title: string;
  value: number | string;
  icon: ReactNode;
  /** Makes the whole tile a link to the place the number comes from. */
  to?: string;
  hint?: string;
};

export function Metric({ title, value, icon, to, hint }: MetricProps) {
  const body = (
    <>
      <div className="cl-metric__icon" aria-hidden="true">{icon}</div>
      <div>
        <p className="cl-metric__label">{title}</p>
        <strong className="cl-metric__value">{value}</strong>
        {hint && <small className="cl-metric__hint">{hint}</small>}
      </div>
    </>
  );
  return to ? <Link className="cl-metric" to={to}>{body}</Link> : <article className="cl-metric">{body}</article>;
}
