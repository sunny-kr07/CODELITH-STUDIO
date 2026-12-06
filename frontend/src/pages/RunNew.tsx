import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { DetailList } from "../components/DetailList";
import { Alert, Button, ButtonLink, Card, EmptyState, PageHeader, SelectField, Skeleton, TextField, TextareaField } from "../components/ui";
import { api } from "../lib/api";
import type { Project, Run } from "../lib/types";

type Values = { project_id: string; title: string; task_description: string; acceptance: string; constraints: string };
type Errors = Partial<Record<"project_id" | "title" | "task_description", string>>;
type Step = 1 | 2 | 3;

const STEPS: { step: Step; label: string; heading: string }[] = [
  { step: 1, label: "Task", heading: "Describe the task" },
  { step: 2, label: "Requirements", heading: "Set requirements" },
  { step: 3, label: "Review", heading: "Review and start" },
];

// Same expression as before: one entry per non-empty line, no trimming.
const lines = (text: string) => text.split("\n").filter(Boolean);

export function RunNew() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [searchParams] = useSearchParams();
  const [step, setStep] = useState<Step>(1);
  const [errors, setErrors] = useState<Errors>({});
  const [values, setValues] = useState<Values>({
    project_id: searchParams.get("project") ?? "",
    title: "",
    task_description: "",
    acceptance: "",
    constraints: "",
  });
  const headingRef = useRef<HTMLHeadingElement>(null);
  const mounted = useRef(false);

  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api<Project[]>("/api/projects") });
  const mutation = useMutation({
    mutationFn: (body: unknown) => api<Run>("/api/runs", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: (run) => {
      qc.invalidateQueries({ queryKey: ["runs"] });
      navigate(`/runs/${run.id}`);
    },
  });

  // Move focus to the step heading when the step changes (not on first load).
  useEffect(() => {
    if (mounted.current) headingRef.current?.focus();
    mounted.current = true;
  }, [step]);

  const projectList = projects.data ?? [];
  const selectedProject = projectList.find((project) => project.id === values.project_id);

  function update<K extends keyof Values>(key: K, value: Values[K]) {
    setValues((current) => ({ ...current, [key]: value }));
    if (key in errors) setErrors((current) => ({ ...current, [key]: undefined }));
  }

  function validateTask(): boolean {
    const next: Errors = {};
    if (!selectedProject) next.project_id = "Select a project.";
    if (!values.title.trim()) next.title = "Enter a task title.";
    if (!values.task_description.trim()) next.task_description = "Describe what should be done.";
    setErrors(next);
    return Object.keys(next).length === 0;
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (step === 1) {
      if (validateTask()) setStep(2);
      return;
    }
    if (step === 2) {
      setStep(3);
      return;
    }
    // Final step: the request body keeps the exact same fields and shapes as before.
    mutation.mutate({
      project_id: values.project_id,
      title: values.title,
      task_description: values.task_description,
      acceptance_criteria: lines(values.acceptance),
      constraints: lines(values.constraints),
    });
  }

  const current = STEPS[step - 1];

  if (projects.isLoading) return <div className="cl-page cl-page--narrow"><Skeleton /></div>;
  if (!projectList.length) {
    return (
      <div className="cl-page cl-page--narrow cl-stack">
        <PageHeader title="New development run" description="Describe the task and define measurable acceptance criteria." />
        {projects.error && <Alert tone="danger" title="Projects could not be loaded">{(projects.error as Error).message}</Alert>}
        <Card><EmptyState title="Create a project first" text="Runs belong to a project. Register a repository or workspace, then come back." action={<ButtonLink to="/projects/new" variant="primary"><Plus size={17} aria-hidden="true" />New project</ButtonLink>} /></Card>
      </div>
    );
  }

  return (
    <div className="cl-page cl-page--narrow cl-stack">
      <PageHeader title="New development run" description="Describe the task and define measurable acceptance criteria." />
      <ol className="cl-stepper" aria-label="Progress">
        {STEPS.map((item) => (
          <li key={item.step} className={item.step < step ? "cl-stepper__item is-done" : "cl-stepper__item"} aria-current={item.step === step ? "step" : undefined}>
            <span className="cl-stepper__num" aria-hidden="true">{item.step}</span>
            <span className="cl-stepper__label">{item.label}<span className="cl-sr-only">{item.step < step ? " (completed)" : ""}</span></span>
          </li>
        ))}
      </ol>

      <Card>
        <form className="cl-form" onSubmit={submit} noValidate>
          <h2 className="cl-step-heading" ref={headingRef} tabIndex={-1}>{`Step ${step} of 3: ${current.heading}`}</h2>

          {step === 1 && (
            <>
              <SelectField label="Project" name="project_id" required value={values.project_id} error={errors.project_id} onChange={(event) => update("project_id", event.target.value)}>
                <option value="">Select a project</option>
                {projectList.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
              </SelectField>
              <TextField label="Task title" name="title" required maxLength={300} value={values.title} error={errors.title} onChange={(event) => update("title", event.target.value)} placeholder="Add user pagination" />
              <TextareaField label="Task description" name="task_description" required rows={6} value={values.task_description} error={errors.task_description} onChange={(event) => update("task_description", event.target.value)} placeholder="Describe the behavior to implement…" />
            </>
          )}

          {step === 2 && (
            <>
              <TextareaField label="Acceptance criteria" name="acceptance" rows={5} value={values.acceptance} onChange={(event) => update("acceptance", event.target.value)} placeholder={"Returns a 200 response\nHandles invalid page values"} hint="One criterion per line. Optional, but measurable criteria make the plan easier to check." />
              <TextareaField label="Constraints" name="constraints" rows={4} value={values.constraints} onChange={(event) => update("constraints", event.target.value)} placeholder="Preserve the existing API format" hint="One constraint per line. Optional." />
            </>
          )}

          {step === 3 && (
            <>
              <DetailList
                items={[
                  { label: "Project", value: selectedProject?.name ?? "—" },
                  { label: "Title", value: values.title },
                  { label: "Description", value: <span className="cl-pre">{values.task_description}</span> },
                  { label: "Acceptance criteria", value: lines(values.acceptance).length ? <ul>{lines(values.acceptance).map((line, index) => <li key={`${index}-${line}`}>{line}</li>)}</ul> : <span className="cl-muted">None</span> },
                  { label: "Constraints", value: lines(values.constraints).length ? <ul>{lines(values.constraints).map((line, index) => <li key={`${index}-${line}`}>{line}</li>)}</ul> : <span className="cl-muted">None</span> },
                ]}
              />
              <Alert tone="info">Starting planning creates the run and generates a plan. You review the plan before implementation starts.</Alert>
            </>
          )}

          {mutation.error && <Alert tone="danger" title="Run could not be created">{(mutation.error as Error).message}</Alert>}

          <div className="cl-form-actions">
            {step === 1 ? (
              <Button onClick={() => navigate(-1)}>Cancel</Button>
            ) : (
              <Button onClick={() => setStep((step - 1) as Step)} disabled={mutation.isPending}>Back</Button>
            )}
            {step < 3 ? (
              <Button type="submit" variant="primary">Next</Button>
            ) : (
              <Button type="submit" variant="primary" loading={mutation.isPending}>{mutation.isPending ? "Generating plan…" : "Start planning"}</Button>
            )}
          </div>
        </form>
      </Card>
    </div>
  );
}
