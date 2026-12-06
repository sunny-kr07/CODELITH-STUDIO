// Shapes of the API responses these screens read. Based on backend/app/db/models.py and api/routes.py.

export type Project = {
  id: string;
  name: string;
  description: string;
  source_type: string;
  repository_url: string | null;
  language: string;
  framework: string;
  test_command: string;
  lint_command: string;
  status: string;
  created_at?: string;
  updated_at?: string;
};

export type Run = {
  id: string;
  project_id: string;
  title: string;
  status: string;
  failure_code?: string | null;
  benchmark_task_id?: string | null;
  created_at: string;
  updated_at?: string;
};

export type Usage = {
  /** The backend counts one per owned run, not individual model calls. */
  model_calls: number;
  output_tokens: number;
  elapsed_seconds: number;
  test_pass_rate: number | null;
  completed_runs: number;
  configured_limits?: { llm_calls: number; repair_cycles: number; run_minutes: number };
};
