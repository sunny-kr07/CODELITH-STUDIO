import { useQuery } from "@tanstack/react-query";
import { Activity, CheckCircle2, FolderKanban, Plus, ShieldCheck, TestTube2 } from "lucide-react";
import { Link } from "react-router-dom";
import { DetailList } from "../components/DetailList";
import { Metric } from "../components/Metric";
import { RunTable } from "../components/RunTable";
import { Alert, ButtonLink, Card, CardHeader, EmptyState, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { api } from "../lib/api";
import { capitalize, formatDuration, formatRelative } from "../lib/format";
import { isActiveRun, needsAttention } from "../lib/runStatus";
import type { Project, Run, Usage } from "../lib/types";

export function Overview() {
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api<Project[]>("/api/projects") });
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => api<Run[]>("/api/runs") });
  const usage = useQuery({ queryKey: ["usage"], queryFn: () => api<Usage>("/api/usage") });

  const projectList = projects.data ?? [];
  const runList = runs.data ?? [];
  const projectNames = new Map(projectList.map((project) => [project.id, project.name]));
  const active = runList.filter((run) => isActiveRun(run.status)).length;
  const awaiting = runList.filter((run) => run.status === "Awaiting Approval").length;
  const attention = runList.filter((run) => needsAttention(run.status));
  const loadError = [projects.error, runs.error, usage.error].find(Boolean) as Error | undefined;
  const limits = usage.data?.configured_limits;

  return (
    <div className="cl-page cl-stack">
      <PageHeader
        title="Overview"
        description="Monitor projects, agent activity and workspace progress."
        action={<ButtonLink to="/runs/new" variant="primary"><Plus size={17} aria-hidden="true" />New run</ButtonLink>}
      />
      {loadError && <Alert tone="danger" title="Some data could not be loaded">{loadError.message}</Alert>}

      <div className="cl-metrics">
        <Metric title="Active runs" value={runs.data ? active : "—"} icon={<Activity size={20} />} to="/runs" />
        <Metric title="Completed runs" value={usage.data ? usage.data.completed_runs : "—"} icon={<CheckCircle2 size={20} />} to="/runs" />
        <Metric title="Test pass rate" value={usage.data ? (usage.data.test_pass_rate == null ? "—" : `${usage.data.test_pass_rate}%`) : "—"} icon={<TestTube2 size={20} />} hint={usage.data && usage.data.test_pass_rate == null ? "No test results yet" : undefined} />
        <Metric title="Pending approvals" value={runs.data ? awaiting : "—"} icon={<ShieldCheck size={20} />} to="/approvals" />
      </div>

      {attention.length > 0 && (
        <Card>
          <CardHeader title="Needs your attention" description="Runs waiting on a decision from you." />
          <ul className="cl-attention">
            {attention.slice(0, 5).map((run) => {
              const waiting = run.status === "Awaiting Approval";
              return (
                <li className="cl-attention__item" key={run.id}>
                  <div>
                    <Link className="cl-attention__title" to={`/runs/${run.id}`}>{run.title}</Link>
                    <p>{projectNames.get(run.project_id) ?? "Unknown project"} · {waiting ? "Plan is waiting for your approval" : "Needs your attention"}</p>
                  </div>
                  <ButtonLink to={`/runs/${run.id}`} size="sm" variant={waiting ? "primary" : "secondary"}>{waiting ? "Review plan" : "Open run"}</ButtonLink>
                </li>
              );
            })}
          </ul>
        </Card>
      )}

      <Card padded={false}>
        <div className="cl-card__pad">
          <CardHeader
            title="Recent runs"
            description="Your latest development workflows."
            action={runList.length ? <ButtonLink to="/runs" variant="ghost" size="sm">View all</ButtonLink> : undefined}
          />
        </div>
        {runs.isLoading ? (
          <div className="cl-card__pad"><Skeleton /></div>
        ) : runList.length ? (
          <RunTable runs={runList.slice(0, 5)} projects={projectList} />
        ) : (
          <EmptyState title="No runs yet" text="Create a project and start your first development run." action={<ButtonLink to="/projects/new"><Plus size={16} aria-hidden="true" />Create project</ButtonLink>} />
        )}
      </Card>

      <div className="cl-grid-2">
        <Card>
          <CardHeader title="Projects" description="Jump back into your work." action={projectList.length ? <ButtonLink to="/projects" variant="ghost" size="sm">View all</ButtonLink> : undefined} />
          {projects.isLoading ? (
            <Skeleton lines={2} />
          ) : projectList.length ? (
            <ul className="cl-link-list">
              {projectList.slice(0, 4).map((project) => (
                <li key={project.id}>
                  <Link to={`/projects/${project.id}`}>
                    <span><strong>{project.name}</strong><small>{project.language || "No language"}{project.framework ? ` · ${project.framework}` : ""}</small></span>
                    <StatusBadge status={capitalize(project.status)} />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState compact title="No projects" text="Register a repository or workspace to begin." action={<ButtonLink to="/projects/new" variant="primary" size="sm"><FolderKanban size={16} aria-hidden="true" />New project</ButtonLink>} />
          )}
        </Card>

        <Card>
          <CardHeader title="Workspace totals" description="Across all of your runs." />
          {usage.isLoading || runs.isLoading ? (
            <Skeleton lines={2} />
          ) : (
            <DetailList
              items={[
                { label: "Total runs", value: runList.length },
                { label: "Completed runs", value: usage.data?.completed_runs ?? "—" },
                { label: "Total run time", value: usage.data ? formatDuration(usage.data.elapsed_seconds) : "—" },
                { label: "Latest activity", value: runList.length ? formatRelative(runList[0].created_at) : "—" },
              ]}
            />
          )}
          {limits && (
            <p className="cl-muted" style={{ marginBottom: 0 }}>
              Limits per run: {limits.llm_calls} model calls, {limits.repair_cycles} repair cycles, {limits.run_minutes} minutes.
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}
