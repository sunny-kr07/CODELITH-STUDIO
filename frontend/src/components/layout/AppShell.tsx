import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { cx } from "../ui";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { buildCrumbs } from "./navigation";
import "../../styles/shell.css";

const COLLAPSE_KEY = "codelith_nav_collapsed";

function readCollapsed() {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === "1";
  } catch {
    return false;
  }
}

function writeCollapsed(value: boolean) {
  try {
    localStorage.setItem(COLLAPSE_KEY, value ? "1" : "0");
  } catch {
    /* storage unavailable: the preference simply is not remembered */
  }
}

type AppShellProps = {
  displayName?: string;
  onSignOut: () => void;
  badges?: Record<string, number>;
  children: ReactNode;
};

export function AppShell({ displayName, onSignOut, badges = {}, children }: AppShellProps) {
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState(readCollapsed);
  // The drawer is open only for the page it was opened on, so navigating closes it without an effect.
  const [drawerPath, setDrawerPath] = useState<string | null>(null);
  const drawerOpen = drawerPath === pathname;
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);

  // Drawer: Escape closes it, page scroll is locked, focus moves in and returns to the menu button on close.
  useEffect(() => {
    if (drawerOpen) {
      const onKeyDown = (event: KeyboardEvent) => {
        if (event.key === "Escape") setDrawerPath(null);
      };
      document.addEventListener("keydown", onKeyDown);
      const previousOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      document.getElementById("cl-sidebar-close")?.focus();
      wasOpen.current = true;
      return () => {
        document.removeEventListener("keydown", onKeyDown);
        document.body.style.overflow = previousOverflow;
      };
    }
    if (wasOpen.current) {
      wasOpen.current = false;
      menuButtonRef.current?.focus();
    }
  }, [drawerOpen]);

  function toggleCollapsed() {
    const next = !collapsed;
    setCollapsed(next);
    writeCollapsed(next);
  }

  return (
    <div className={cx("cl-shell", collapsed && "is-collapsed")}>
      <a
        className="cl-skip-link"
        href="#main-content"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("main-content")?.focus();
        }}
      >
        Skip to main content
      </a>
      <Sidebar collapsed={collapsed} open={drawerOpen} onClose={() => setDrawerPath(null)} badges={badges} />
      {drawerOpen && <div className="cl-shell__backdrop" aria-hidden="true" onClick={() => setDrawerPath(null)} />}
      <div className="cl-shell__body">
        <Topbar
          crumbs={buildCrumbs(pathname)}
          displayName={displayName}
          onSignOut={onSignOut}
          collapsed={collapsed}
          onToggleCollapsed={toggleCollapsed}
          drawerOpen={drawerOpen}
          onOpenDrawer={() => setDrawerPath(pathname)}
          menuButtonRef={menuButtonRef}
        />
        <main id="main-content" tabIndex={-1} className="cl-shell__main">{children}</main>
      </div>
    </div>
  );
}
