import { Link, NavLink } from "react-router-dom";
import { X } from "lucide-react";
import { IconButton, cx } from "../ui";
import { navGroups } from "./navigation";

type SidebarProps = {
  /** Desktop only: icon-only rail. Ignored inside the mobile drawer. */
  collapsed: boolean;
  /** Mobile drawer visibility. */
  open: boolean;
  onClose: () => void;
  /** Attention counts keyed by route, for example { "/approvals": 2 }. */
  badges: Record<string, number>;
};

export function Sidebar({ collapsed, open, onClose, badges }: SidebarProps) {
  return (
    <aside id="cl-sidebar" aria-label="Sidebar" className={cx("cl-sidebar", collapsed && "is-collapsed", open && "is-open")}>
      <div className="cl-sidebar__brand">
        <Link to="/dashboard" className="cl-sidebar__brand-link" aria-label="CODELITH STUDIO, go to Overview">
          <img className="cl-sidebar__logo" src="/codelith-logo.png" alt="" />
          <span className="cl-sidebar__name">CODELITH STUDIO</span>
        </Link>
        <IconButton id="cl-sidebar-close" label="Close navigation" className="cl-sidebar__close" onClick={onClose}>
          <X size={18} />
        </IconButton>
      </div>
      <nav className="cl-nav" aria-label="Primary">
        {navGroups.map((group) => {
          const headingId = `cl-nav-${group.label.toLowerCase()}`;
          return (
            <div className="cl-nav__group" key={group.label}>
              <p className="cl-nav__group-label" id={headingId}>{group.label}</p>
              <ul aria-labelledby={headingId}>
                {group.items.map(({ to, label, icon: Icon }) => {
                  const count = badges[to] ?? 0;
                  return (
                    <li key={to}>
                      <NavLink to={to} title={label} className={({ isActive }) => cx("cl-nav__item", isActive && "is-active")}>
                        <Icon size={18} aria-hidden="true" />
                        <span className="cl-nav__label">{label}</span>
                        {count > 0 && (
                          <>
                            <span className="cl-nav__badge" aria-hidden="true">{count}</span>
                            <span className="cl-sr-only">{count} awaiting your attention</span>
                          </>
                        )}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </nav>
    </aside>
  );
}
