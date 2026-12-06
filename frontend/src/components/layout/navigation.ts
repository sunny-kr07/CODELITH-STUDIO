import { Activity, Boxes, FolderKanban, Gauge, LayoutDashboard, Network, Settings, ShieldCheck } from "lucide-react";
import type { ComponentType } from "react";
import type { Crumb } from "../ui";

export type NavItem = {
  to: string;
  label: string;
  icon: ComponentType<{ size?: number; "aria-hidden"?: boolean | "true" | "false" }>;
};
export type NavGroup = { label: string; items: NavItem[] };

/** Every entry maps to a route that exists in App.tsx. Do not add destinations without a real route. */
export const navGroups: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { to: "/projects", label: "Projects", icon: FolderKanban },
    ],
  },
  {
    label: "Development",
    items: [
      { to: "/runs", label: "Agent Runs", icon: Activity },
      { to: "/approvals", label: "Approvals", icon: ShieldCheck },
      { to: "/evaluations", label: "Evaluations", icon: Gauge },
    ],
  },
  {
    label: "Management",
    items: [
      { to: "/integrations", label: "Integrations", icon: Network },
      { to: "/usage", label: "Usage", icon: Boxes },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

const SUBPAGE_LABELS: Record<string, string> = { changes: "Changes", tests: "Test evidence" };

/** Breadcrumbs derived from the URL only; no extra API calls. Group names are labels, not links. */
export function buildCrumbs(pathname: string): Crumb[] {
  const [section, id, sub] = pathname.split("/").filter(Boolean);
  const match = navGroups
    .flatMap((group) => group.items.map((item) => ({ group: group.label, item })))
    .find(({ item }) => item.to === `/${section}`);
  if (!match) return [{ label: "CODELITH STUDIO" }];

  const crumbs: Crumb[] = [{ label: match.group }, { label: match.item.label, to: match.item.to }];
  if (!id) return crumbs;
  if (id === "new") {
    crumbs.push({ label: section === "projects" ? "New project" : "New run" });
    return crumbs;
  }
  crumbs.push({ label: section === "projects" ? "Project details" : `Run ${id.slice(0, 8)}`, to: `/${section}/${id}` });
  if (sub) crumbs.push({ label: SUBPAGE_LABELS[sub] ?? sub });
  return crumbs;
}
