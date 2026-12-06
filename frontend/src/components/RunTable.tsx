import { Link } from "react-router-dom";
import { formatDateTime } from "../lib/format";
import type { Project, Run } from "../lib/types";
import { StatusBadge } from "./ui";

type RunTableProps = {
  runs: Run[];
  /** Used to show project names. Without it the short project id is shown. */
  projects?: Project[];
  showProject?: boolean;
};

export function RunTable({ runs, projects, showProject = true }: RunTableProps) {
  const names = new Map((projects ?? []).map((project) => [project.id, project.name]));
  return (
    <div className="cl-table-wrap">
      <table className="cl-table">
        <caption className="cl-sr-only">Agent runs</caption>
        <thead>
          <tr>
            <th scope="col">Run</th>
            {showProject && <th scope="col">Project</th>}
            <th scope="col">Status</th>
            <th scope="col">Created</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr key={run.id}>
              <td className="cl-table__title">
                <Link to={`/runs/${run.id}`}>{run.title}</Link>
                <small>{run.id.slice(0, 8)}</small>
              </td>
              {showProject && <td>{names.get(run.project_id) ?? run.project_id.slice(0, 8)}</td>}
              <td><StatusBadge status={run.status} /></td>
              <td>{formatDateTime(run.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
