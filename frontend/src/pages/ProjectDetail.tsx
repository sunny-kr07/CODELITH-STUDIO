import { useQuery } from "@tanstack/react-query";
import { Activity, CheckCircle2, FolderKanban, Plus } from "lucide-react";
import { useParams } from "react-router-dom";
import { DetailList } from "../components/DetailList";
import { Metric } from "../components/Metric";
import { RunTable } from "../components/RunTable";
import { Alert, ButtonLink, Card, CardHeader, EmptyState, PageHeader, Skeleton, StatusBadge } from "../components/ui";
import { api } from "../lib/api";
import { capitalize, isHttpUrl, repoLabel } from "../lib/format";
import { isActiveRun } from "../lib/runStatus";
import type { Project, Run } from "../lib/types";

function Command({ value }: { value: string }) {
  return value ? <code className="cl-code">{value}</code> : <span className="cl-muted">Not configured</span>;
}

export function ProjectDetail() {
  const { projectId } = useParams();
  const project = useQuery({ queryKey: ["project", projectId], queryFn: () => api<Project>(`/api/projects/${projectId}`) });
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => api<Run[]>("/api/runs") });

  if (project.isLoading) return <div className="cl-page"><Skeleton /></div>;
  if (project.isError || !project.data) {
    return (
      <div className="cl-page cl-stack">
        <Alert tone="danger" title="Project unavailable">{(project.error as Error | null)?.message ?? "This project could not be loaded."}</Alert>
        <div><ButtonLink to="/projects">Back to projects</ButtonLink></div>
      </div>
    );
  }

  const data = project.data;
  const projectRuns = (runs.data ?? []).filter((run) => run.project_id === projectId);
  const activeCount = projectRuns.filter((run) => isActiveRun(run.status)).length;
  const completedCount = projectRuns.filter((run) => run.status === "Completed").length;

  return (
    <div className="cl-page cl-stack">
      <PageHeader
        title={data.name}
        description={data.description || "Project repository and verification configuration."}
        action={<ButtonLink to={`/runs/new?project=${data.id}`} variant="primary"><Plus size={17} aria-hidden="true" />New run</ButtonLink>}
      />

      <div className="cl-metrics">
        <Metric title="Runs" value={runs.data ? projectRuns.length : "—"} icon={<FolderKanban size={20} />} />
        <Metric title="Active" value={runs.data ? activeCount : "—"} icon={<Activity size={20} />} />
        <Metric title="Completed" value={runs.data ? completedCount : "—"} icon={<CheckCircle2 size={20} />} />
      </div>

      <Card>
        <CardHeader title="Repository & environment" description="Configured source and verification commands." action={<StatusBadge status={capitalize(data.status)} />} />
        <DetailList
          items={[
            { label: "Source", value: capitalize(data.source_type) },
            {
              label: "Repository",
              value: data.repository_url
                ? isHttpUrl(data.repository_url)
                  ? <a href={data.repository_url} target="_blank" rel="noreferrer noopener">{repoLabel(data.repository_url)}</a>
                  : data.repository_url
                : <span className="cl-muted">Not configured</span>,
            },
            { label: "Language", value: data.language || <span className="cl-muted">Unspecified</span> },
            { label: "Framework", value: data.framework || <span className="cl-muted">Unspecified</span> },
            { label: "Test command", value: <Command value={data.test_command} /> },
            { label: "Lint command", value: <Command value={data.lint_command} /> },
          ]}
        />
      </Card>

      <Card padded={false}>
        <div className="cl-card__pad">
          <CardHeader title="Runs" description={runs.data ? `${projectRuns.length} run${projectRuns.length === 1 ? "" : "s"} for this project.` : "Loading runs…"} />
        </div>
        {runs.isLoading ? (
          <div className="cl-card__pad"><Skeleton /></div>
        ) : runs.error ? (
          <div className="cl-card__pad"><Alert tone="danger" title="Runs could not be loaded">{(runs.error as Error).message}</Alert></div>
        ) : projectRuns.length ? (
          <RunTable runs={projectRuns} showProject={false} />
        ) : (
          <EmptyState compact title="No runs yet" text="Create the first run for this project." action={<ButtonLink to={`/runs/new?project=${data.id}`} variant="primary" size="sm">Start run</ButtonLink>} />
        )}
      </Card>
    </div>
  );
}
