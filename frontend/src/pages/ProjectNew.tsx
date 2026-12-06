import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Button, Card, PageHeader, TextField, TextareaField } from "../components/ui";
import { api } from "../lib/api";

export function ProjectNew() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const mutation = useMutation({
    mutationFn: (body: Record<string, FormDataEntryValue>) => api("/api/projects", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["projects"] });
      navigate("/projects");
    },
  });

  // The request body is exactly the form fields as entered (same keys as before): name, description,
  // language, framework, repository_url, test_command, lint_command.
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    mutation.mutate(Object.fromEntries(new FormData(event.currentTarget)));
  }

  return (
    <div className="cl-page cl-page--narrow cl-stack">
      <PageHeader title="New project" description="Configure a source and its verification commands." />
      <Card>
        <form className="cl-form" onSubmit={submit}>
          <section className="cl-form-section">
            <div>
              <h2 className="cl-form-section__title">Basics</h2>
              <p className="cl-form-section__text">Give the project a name your team will recognise.</p>
            </div>
            <TextField label="Project name" name="name" required placeholder="Acme API" />
            <TextareaField label="Description" name="description" rows={3} placeholder="What does this project do?" hint="Optional." />
          </section>

          <section className="cl-form-section">
            <div>
              <h2 className="cl-form-section__title">Repository</h2>
              <p className="cl-form-section__text">Where the code lives.</p>
            </div>
            <TextField label="Repository URL" name="repository_url" placeholder="https://github.com/team/project" hint="Optional. A public HTTPS repository URL from GitHub, GitLab or Bitbucket." />
          </section>

          <section className="cl-form-section">
            <div>
              <h2 className="cl-form-section__title">Stack</h2>
              <p className="cl-form-section__text">Helps agents understand the codebase.</p>
            </div>
            <div className="cl-form-grid">
              <TextField label="Language" name="language" placeholder="Python" />
              <TextField label="Framework" name="framework" placeholder="FastAPI" />
            </div>
          </section>

          <section className="cl-form-section" style={{ borderBottom: 0, paddingBottom: 0 }}>
            <div>
              <h2 className="cl-form-section__title">Verification commands</h2>
              <p className="cl-form-section__text">Commands used to check changes, for example the test suite.</p>
            </div>
            <div className="cl-form-grid">
              <TextField label="Test command" name="test_command" placeholder="pytest" />
              <TextField label="Lint command" name="lint_command" placeholder="ruff check ." />
            </div>
          </section>

          {mutation.error && <Alert tone="danger" title="Project could not be created">{(mutation.error as Error).message}</Alert>}
          <div className="cl-form-actions">
            <Button onClick={() => navigate(-1)}>Cancel</Button>
            <Button type="submit" variant="primary" loading={mutation.isPending}>{mutation.isPending ? "Creating…" : "Create project"}</Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
