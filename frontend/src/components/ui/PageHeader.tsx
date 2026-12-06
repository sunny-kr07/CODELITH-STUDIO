import type { ReactNode } from "react";

export function PageHeader({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return (
    <div className="cl-page-header">
      <div>
        <h1 className="cl-page-header__title">{title}</h1>
        {description && <p className="cl-page-header__description">{description}</p>}
      </div>
      {action}
    </div>
  );
}
