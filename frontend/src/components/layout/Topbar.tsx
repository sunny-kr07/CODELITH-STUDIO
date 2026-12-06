import { Menu } from "lucide-react";
import type { Ref } from "react";
import { Breadcrumbs, Button, IconButton } from "../ui";
import type { Crumb } from "../ui";

type TopbarProps = {
  crumbs: Crumb[];
  displayName?: string;
  onSignOut: () => void;
  collapsed: boolean;
  onToggleCollapsed: () => void;
  drawerOpen: boolean;
  onOpenDrawer: () => void;
  menuButtonRef: Ref<HTMLButtonElement>;
};

function initials(name?: string) {
  const letters = (name ?? "").split(" ").filter(Boolean).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
  return letters || "U";
}

export function Topbar({ crumbs, displayName, onSignOut, collapsed, onToggleCollapsed, drawerOpen, onOpenDrawer, menuButtonRef }: TopbarProps) {
  return (
    <header className="cl-topbar">
      {/* Two buttons, one per layout, so no JavaScript viewport detection is needed. CSS shows the right one. */}
      <IconButton
        ref={menuButtonRef}
        label="Open navigation"
        className="cl-topbar__menu cl-topbar__menu--mobile"
        aria-expanded={drawerOpen}
        aria-controls="cl-sidebar"
        onClick={onOpenDrawer}
      >
        <Menu size={20} />
      </IconButton>
      <IconButton
        label={collapsed ? "Expand navigation" : "Collapse navigation"}
        className="cl-topbar__menu cl-topbar__menu--desktop"
        aria-expanded={!collapsed}
        aria-controls="cl-sidebar"
        onClick={onToggleCollapsed}
      >
        <Menu size={20} />
      </IconButton>
      <div className="cl-topbar__crumbs"><Breadcrumbs items={crumbs} /></div>
      <div className="cl-topbar__user">
        <span className="cl-avatar" aria-hidden="true">{initials(displayName)}</span>
        <span className="cl-topbar__user-name">{displayName || "CODELITH STUDIO user"}</span>
        <Button size="sm" onClick={onSignOut}>Sign out</Button>
      </div>
    </header>
  );
}
