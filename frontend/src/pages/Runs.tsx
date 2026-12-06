import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { RunTable } from "../components/RunTable";
import { Alert, Button, ButtonLink, Card, EmptyState, PageHeader, SelectField, Skeleton, TextField } from "../components/ui";
import { api } from "../lib/api";
import type { Project, Run } from "../lib/types";

export function Runs() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [projectId, setProjectId] = useState("");
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => api<Run[]>("/api/runs") });
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api<Project[]>("/api/projects") });

  const list = runs.data ?? [];
  const projectList = projects.data ?? [];
  // Only offer statuses and projects that actually appear in the data.
  const statuses = Array.from(new Set(list.map((run) => run.status))).sort();
  const projectIds = new Set(list.map((run) => run.project_id));
  const projectOptions = projectList.filter((project) => projectIds.has(project.id));

  const query = search.trim().toLowerCase();
  const visible = list.filter(
    (run) =>
      (!status || run.status === status) &&
      (!projectId || run.project_id === projectId) &&
      (!query || run.title.toLowerCase().includes(query) || run.id.toLowerCase().startsWith(query)),
  );
  const filtering = Boolean(query || status || projectId);

  function clearFilters() {
    setSearch("");
    setStatus("");
    setProjectId("");
  }

  return (
    <div className="cl-page cl-stack">
      <PageHeader
        title="Agent runs"
        description="Inspect implementation workflows and their evidence."
        action={<ButtonLink to="/runs/new" variant="primary"><Plus size={17} aria-hidden="true" />New run</ButtonLink>}
      />
      {runs.error && <Alert tone="danger" title="Runs could not be loaded">{(runs.error as Error).message}</Alert>}

      {list.length > 0 && (
        <div className="cl-toolbar">
          <div className="cl-toolbar__search">
            <TextField label="Search runs" type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Title or run ID" />
          </div>
          <SelectField label="Status" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All statuses</option>
            {statuses.map((value) => <option key={value} value={value}>{value}</option>)}
          </SelectField>
          <SelectField label="Project" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
            <option value="">All projects</option>
            {projectOptions.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
          </SelectField>
          {filtering && <Button onClick={clearFilters}>Clear filters</Button>}
        </div>
      )}
      {list.length > 0 && <p className="cl-result-count" role="status">{filtering ? `Showing ${visible.length} of ${list.length} runs` : `${list.length} run${list.length === 1 ? "" : "s"}`}</p>}

      <Card padded={false}>
        {runs.isLoading ? (
          <div className="cl-card__pad" style={{ paddingBottom: 24 }}><Skeleton /></div>
        ) : visible.length ? (
          <RunTable runs={visible} projects={projectList} />
        ) : list.length ? (
          <EmptyState title="No matching runs" text="No runs match the current filters." action={<Button onClick={clearFilters}>Clear filters</Button>} />
        ) : !runs.error ? (
          <EmptyState title="No agent runs" text="Start a run from a project." action={<ButtonLink to="/runs/new" variant="primary"><Plus size={17} aria-hidden="true" />New run</ButtonLink>} />
        ) : null}
      </Card>
    </div>
  );
}
