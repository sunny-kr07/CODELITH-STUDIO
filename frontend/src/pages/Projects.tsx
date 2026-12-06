import { useQuery } from "@tanstack/react-query";
import { FolderKanban, Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Alert, Button, ButtonLink, Card, EmptyState, PageHeader, Skeleton, StatusBadge, TextField } from "../components/ui";
import { api } from "../lib/api";
import { capitalize, formatRelative, isHttpUrl, parseApiDate, repoLabel } from "../lib/format";
import type { Project, Run } from "../lib/types";

function ProjectCard({ project, latestRun }: { project: Project; latestRun?: Run }) {
  const chips = [project.language, project.framework].filter(Boolean);
  return (
    <Card className="cl-project-card">
      <div className="cl-project-card__top">
        <div style={{ display: "flex", gap: 12, minWidth: 0 }}>
          <span className="cl-metric__icon" aria-hidden="true"><FolderKanban size={20} /></span>
          <h2 className="cl-project-card__title"><Link to={`/projects/${project.id}`}>{project.name}</Link></h2>
        </div>
        <StatusBadge status={capitalize(project.status)} />
      </div>
      <p className="cl-project-card__desc">{project.description || "No description"}</p>
      {chips.length > 0 && <ul className="cl-chips">{chips.map((chip) => <li className="cl-chip" key={chip}>{chip}</li>)}</ul>}
      {project.repository_url && (
        <p className="cl-project-card__repo" title={project.repository_url}>
          {isHttpUrl(project.repository_url) ? <a href={project.repository_url} target="_blank" rel="noreferrer noopener">{repoLabel(project.repository_url)}</a> : project.repository_url}
        </p>
      )}
      <p className="cl-project-card__last">
        {latestRun ? <>Last run <StatusBadge status={latestRun.status} /> {formatRelative(latestRun.created_at)}</> : "No runs yet"}
      </p>
      <div className="cl-project-card__actions">
        <ButtonLink to={`/projects/${project.id}`}>View details</ButtonLink>
        <ButtonLink to={`/runs/new?project=${project.id}`} variant="primary">Start run</ButtonLink>
      </div>
    </Card>
  );
}

export function Projects() {
  const [search, setSearch] = useState("");
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api<Project[]>("/api/projects") });
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => api<Run[]>("/api/runs") });

  const latestByProject = new Map<string, Run>();
  for (const run of runs.data ?? []) {
    const current = latestByProject.get(run.project_id);
    if (!current || parseApiDate(run.created_at) > parseApiDate(current.created_at)) latestByProject.set(run.project_id, run);
  }

  const query = search.trim().toLowerCase();
  const list = projects.data ?? [];
  const visible = query
    ? list.filter((project) => [project.name, project.description, project.language, project.framework, project.repository_url ?? ""].some((value) => value.toLowerCase().includes(query)))
    : list;

  return (
    <div className="cl-page cl-stack">
      <PageHeader
        title="Projects"
        description="Repositories and workspaces available to CODELITH STUDIO."
        action={<ButtonLink to="/projects/new" variant="primary"><Plus size={17} aria-hidden="true" />New project</ButtonLink>}
      />
      {projects.error && <Alert tone="danger" title="Projects could not be loaded">{(projects.error as Error).message}</Alert>}
      {list.length > 0 && (
        <div className="cl-toolbar">
          <div className="cl-toolbar__search">
            <TextField label="Search projects" type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name, language, framework or repository" />
          </div>
          <p className="cl-result-count" role="status">{query ? `Showing ${visible.length} of ${list.length} projects` : `${list.length} project${list.length === 1 ? "" : "s"}`}</p>
        </div>
      )}
      {projects.isLoading ? (
        <Skeleton />
      ) : visible.length ? (
        <div className="cl-project-grid">
          {visible.map((project) => <ProjectCard key={project.id} project={project} latestRun={latestByProject.get(project.id)} />)}
        </div>
      ) : list.length ? (
        <Card><EmptyState title="No matching projects" text="Try a different search term." action={<Button onClick={() => setSearch("")}>Clear search</Button>} /></Card>
      ) : !projects.error ? (
        <Card><EmptyState title="Create your first project" text="Register a repository or local workspace to begin." action={<ButtonLink to="/projects/new" variant="primary"><Plus size={17} aria-hidden="true" />New project</ButtonLink>} /></Card>
      ) : null}
    </div>
  );
}
