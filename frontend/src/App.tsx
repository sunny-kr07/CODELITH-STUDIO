import { BrowserRouter, NavLink, Navigate, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Boxes, CheckCircle2, CircleDot, Download, FolderKanban, Gauge, LayoutDashboard, Menu, Network, Plus, Settings, ShieldCheck, TestTube2, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import "./App.css";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const queryClient = new QueryClient();

async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const token = localStorage.getItem("codelith_token");
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail;
    const message = typeof detail === "string" ? detail : detail?.message;
    throw new Error(message || "Request failed");
  }
  return response.json();
}

const nav = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/runs", label: "Agent Runs", icon: Activity },
  { to: "/approvals", label: "Approvals", icon: ShieldCheck },
  { to: "/evaluations", label: "Evaluations", icon: Gauge },
  { to: "/integrations", label: "Integrations", icon: Network },
  { to: "/usage", label: "Usage", icon: Boxes },
];

function Login({ onLogin }: { onLogin:(token:string)=>void }) {
  const [mode,setMode] = useState<"login"|"register">("login");
  const [error,setError] = useState("");
  const [pending,setPending] = useState(false);
  async function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    setPending(true);
    const form = new FormData(e.currentTarget);
    const body = mode === "register"
      ? { email:form.get("email"), display_name:form.get("display_name"), password:form.get("password") }
      : { email:form.get("email"), password:form.get("password") };
    try {
      const result = await api<{access_token:string}>(
        mode === "register" ? "/api/auth/register" : "/api/auth/login",
        { method:"POST", body:JSON.stringify(body) },
      );
      localStorage.setItem("codelith_token", result.access_token);
      onLogin(result.access_token);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPending(false);
    }
  }
  return <main className="login-page">
    <section className="login-visual" aria-label="CODELITH STUDIO">
      <div className="login-brand"><img className="brand-logo" src="/codelith-logo.png" alt="CODELITH STUDIO"/><strong>CODELITH STUDIO</strong></div>
      <div className="login-visual-content">
        <span className="login-kicker">AI development workspace</span>
        <h2>Plan. Build. Verify.</h2>
        <p>Turn software tasks into reviewed changes with controlled agents and deterministic test evidence.</p>
        <div className="login-orbit" aria-hidden="true">
          <div className="orbit-ring ring-one"/>
          <div className="orbit-ring ring-two"/>
          <img src="/codelith-logo.png" alt="" />
        </div>
      </div>
    </section>
    <section className="login-panel">
      <form className="login-card" onSubmit={submit}>
        <div className="login-mobile-brand"><img className="brand-logo" src="/codelith-logo.png" alt="CODELITH STUDIO"/><strong>CODELITH STUDIO</strong></div>
        <span className="login-kicker">Welcome</span>
        <h1>{mode === "login" ? "Sign in to CODELITH STUDIO" : "Create your account"}</h1>
        <p className="login-description">{mode === "login" ? "Continue to your development workspace." : "Start managing projects and agent workflows."}</p>
        {mode === "register" && <label className="field"><span>Display name</span><input name="display_name" autoComplete="name" required placeholder="Your name"/></label>}
        <label className="field"><span>Email address</span><input name="email" type="email" autoComplete="email" required placeholder="name@company.com"/></label>
        <label className="field"><span>Password</span><input name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={8} required placeholder="At least 8 characters"/></label>
        {error && <div className="error" role="alert">{error}</div>}
        <button className="primary login-submit" disabled={pending}>{pending ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}</button>
        <div className="login-divider"><span>or</span></div>
        <button type="button" className="secondary login-switch" onClick={()=>setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Create a new account" : "Back to sign in"}
        </button>
      </form>
    </section>
  </main>;
}

function StatusBadge({ status }: { status: string }) {
  const tone = ["Completed", "Approved"].includes(status) ? "positive" : ["Failed", "Rejected"].includes(status) ? "danger" : ["Awaiting Approval", "Needs Attention"].includes(status) ? "attention" : "neutral";
  return <span className={`status ${tone}`}><span />{status}</span>;
}

function Shell() {
  const [open, setOpen] = useState(false);
  const [token, setToken] = useState(() => localStorage.getItem("codelith_token"));
  const [profile, setProfile] = useState<{display_name:string}|null>(null);
  useEffect(() => {
    if (!token) return;
    api<{display_name:string}>("/api/auth/me")
      .then(setProfile)
      .catch(() => {
        localStorage.removeItem("codelith_token");
        setToken(null);
      });
  }, [token]);
  if (!token) {
    return <Routes><Route path="*" element={<Login onLogin={(value)=>setToken(value)}/>} /></Routes>;
  }
  return (
    <div className="app-shell">
      <aside className={open ? "sidebar open" : "sidebar"}>
        <div className="brand"><img className="brand-logo" src="/codelith-logo.png" alt="CODELITH STUDIO"/><span>CODELITH STUDIO</span><button className="close-nav" onClick={() => setOpen(false)}><X /></button></div>
        <nav>{nav.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}><Icon size={18} /><span>{label}</span></NavLink>)}</nav>
        <NavLink to="/settings" className="nav-item settings"><Settings size={18} /><span>Settings</span></NavLink>
      </aside>
      {open && <button className="nav-backdrop" aria-label="Close navigation" onClick={() => setOpen(false)} />}
      <main>
        <header className="topbar">
          <button className="menu-button" onClick={() => setOpen(true)}><Menu size={20} /></button>
          <div className="breadcrumb">CODELITH STUDIO <span>/</span> Workspace</div>
          <button className="profile profile-button" onClick={() => { localStorage.removeItem("codelith_token"); setToken(null); window.location.assign("/"); }}><span className="avatar">{(profile?.display_name || "SK").split(" ").map(part=>part[0]).join("").slice(0,2).toUpperCase()}</span><div><strong>{profile?.display_name || "CODELITH STUDIO user"}</strong><small>Sign out</small></div></button>
        </header>
        <Routes>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<Overview />} />
          <Route path="/projects" element={<Projects />} />
          <Route path="/projects/new" element={<ProjectNew />} />
          <Route path="/projects/:projectId" element={<ProjectDetail />} />
          <Route path="/runs" element={<Runs />} />
          <Route path="/runs/new" element={<RunNew />} />
          <Route path="/runs/:runId" element={<RunDetail />} />
          <Route path="/runs/:runId/changes" element={<RunChanges />} />
          <Route path="/runs/:runId/tests" element={<RunTests />} />
          <Route path="/approvals" element={<Approvals />} />
          <Route path="/evaluations" element={<Placeholder title="Evaluations" />} />
          <Route path="/integrations" element={<Integrations />} />
          <Route path="/usage" element={<Usage />} />
          <Route path="/settings" element={<Placeholder title="Settings" />} />
        </Routes>
      </main>
    </div>
  );
}

function PageHeader({ title, description, action }: { title: string; description: string; action?: React.ReactNode }) {
  return <div className="page-header"><div><h1>{title}</h1><p>{description}</p></div>{action}</div>;
}

function Overview() {
  const projects = useQuery({ queryKey:["projects"], queryFn:()=>api<any[]>("/api/projects") });
  const runs = useQuery({ queryKey:["runs"], queryFn:()=>api<any[]>("/api/runs") });
  const usage = useQuery({ queryKey:["usage"], queryFn:()=>api<any>("/api/usage") });
  const navigate = useNavigate();
  const active = runs.data?.filter(r => !["Completed","Rejected","Cancelled","Failed"].includes(r.status)).length || 0;
  const completed = usage.data?.completed_runs || 0;
  const pending = runs.data?.filter(r => r.status === "Awaiting Approval").length || 0;
  return <div className="content dashboard-page">
    <PageHeader title="Overview" description="Monitor projects, agent activity and workspace progress." action={<button className="primary" onClick={()=>navigate("/runs/new")}><Plus size={17}/>New run</button>} />
    <div className="metrics">
      <Metric title="Active runs" value={active} icon={<Activity />} />
      <Metric title="Completed tasks" value={completed} icon={<CheckCircle2 />} />
      <Metric title="Test pass rate" value={usage.data?.test_pass_rate == null ? "—" : `${usage.data.test_pass_rate}%`} icon={<TestTube2 />} />
      <Metric title="Pending approvals" value={pending} icon={<ShieldCheck />} />
    </div>
    <section className="card">
      <div className="card-head"><div><h2>Recent runs</h2><p>Your latest development workflows</p></div>{runs.data && <button className="text-button" onClick={()=>navigate("/runs")}>View all</button>}</div>
      {runs.isLoading ? <Skeleton /> : runs.data?.length ? <RunTable runs={runs.data.slice(0,5)} /> : <Empty title="No runs yet" text="Create a project and start your first development run." action={<button className="secondary" onClick={()=>navigate("/projects/new")}><Plus size={16}/>Create project</button>} />}
    </section>
    <div className="lower-grid">
      <section className="card"><div className="card-head"><div><h2>Project shortcuts</h2><p>Jump back into active work</p></div></div>{projects.data?.length ? <div className="project-list">{projects.data.slice(0,4).map(p=><button key={p.id} onClick={()=>navigate(`/projects/${p.id}`)}><div className="project-icon"><FolderKanban size={18}/></div><div><strong>{p.name}</strong><small>{p.language || "No language"} · {p.status}</small></div></button>)}</div> : <Empty compact title="No projects" text="Add a repository or workspace." />}</section>
      <section className="card"><div className="card-head"><div><h2>Usage snapshot</h2><p>Current workspace limits</p></div></div><div className="usage-list"><UsageRow label="LLM calls" value={usage.data?.model_calls || 0} max={20}/><UsageRow label="Output tokens" value={usage.data?.output_tokens || 0} max={20000}/><UsageRow label="Run time" value={usage.data?.elapsed_seconds || 0} max={900}/></div></section>
    </div>
  </div>;
}

function Metric({ title, value, icon }: { title:string; value:number|string; icon:React.ReactNode }) {
  return <article className="metric"><div className="metric-icon">{icon}</div><div><p>{title}</p><strong>{value}</strong></div></article>;
}

function RunTable({ runs }: { runs:any[] }) {
  const navigate=useNavigate();
  return <div className="table"><div className="table-row table-head"><span>Run</span><span>Project</span><span>Status</span><span>Created</span></div>{runs.map(r=><button className="table-row" key={r.id} onClick={()=>navigate(`/runs/${r.id}`)}><span><strong>{r.title}</strong><small>{r.id.slice(0,8)}</small></span><span>{r.project_id.slice(0,8)}</span><span><StatusBadge status={r.status}/></span><span>{new Date(r.created_at).toLocaleDateString()}</span></button>)}</div>;
}

function Projects() {
  const navigate=useNavigate();
  const {data, isLoading} = useQuery({queryKey:["projects"], queryFn:()=>api<any[]>("/api/projects")});
  return <div className="content"><PageHeader title="Projects" description="Repositories and workspaces available to Codelith." action={<button className="primary" onClick={()=>navigate("/projects/new")}><Plus size={17}/>New project</button>} />{isLoading?<Skeleton/>:data?.length?<div className="project-grid">{data.map(p=><article className="project-card" key={p.id}><div className="project-card-top"><div className="project-icon"><FolderKanban/></div><StatusBadge status={p.status}/></div><h3>{p.name}</h3><p>{p.description||"No description"}</p><div className="tags"><span>{p.language||"Unspecified"}</span><span>{p.framework||"No framework"}</span></div><div className="project-card-actions"><button className="secondary" onClick={()=>navigate(`/projects/${p.id}`)}>View details</button><button className="primary" onClick={()=>navigate("/runs/new")}>Start run</button></div></article>)}</div>:<Empty title="Create your first project" text="Register a repository or local workspace to begin." action={<button className="primary" onClick={()=>navigate("/projects/new")}><Plus size={17}/>New project</button>}/>}</div>;
}

function ProjectDetail() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const project = useQuery({
    queryKey:["project",projectId],
    queryFn:()=>api<any>(`/api/projects/${projectId}`),
  });
  const runs = useQuery({
    queryKey:["runs"],
    queryFn:()=>api<any[]>("/api/runs"),
  });
  const ownedRuns = runs.data?.filter(run=>run.project_id === projectId) || [];
  if (project.isLoading) return <div className="content"><Skeleton/></div>;
  if (project.isError) return <div className="content"><Empty title="Project unavailable" text={(project.error as Error).message}/></div>;
  const data = project.data;
  return <div className="content">
    <PageHeader title={data.name} description={data.description || "Project repository and verification configuration."} action={<button className="primary" onClick={()=>navigate("/runs/new")}><Plus size={17}/>New run</button>}/>
    <div className="lower-grid">
      <section className="card">
        <div className="card-head"><div><h2>Repository & environment</h2><p>Configured source and commands</p></div></div>
        <div className="detail-list">
          <DetailRow label="Source" value={data.source_type}/>
          <DetailRow label="Language" value={data.language || "Unspecified"}/>
          <DetailRow label="Framework" value={data.framework || "Unspecified"}/>
          <DetailRow label="Repository" value={data.repository_url || "Not configured"}/>
          <DetailRow label="Test command" value={data.test_command || "Not configured"}/>
          <DetailRow label="Lint command" value={data.lint_command || "Not configured"}/>
        </div>
      </section>
      <section className="card">
        <div className="card-head"><div><h2>Recent runs</h2><p>{ownedRuns.length} run(s)</p></div></div>
        {ownedRuns.length ? <RunTable runs={ownedRuns.slice(0,5)} /> : <Empty compact title="No runs" text="Create the first run for this project."/>}
      </section>
    </div>
  </div>;
}

function DetailRow({label,value}:{label:string;value:string}) {
  return <div className="detail-row"><span>{label}</span><strong>{value}</strong></div>;
}

function ProjectNew() {
  const navigate=useNavigate(); const qc=useQueryClient();
  const mutation=useMutation({mutationFn:(body:any)=>api("/api/projects",{method:"POST",body:JSON.stringify(body)}),onSuccess:()=>{qc.invalidateQueries({queryKey:["projects"]});navigate("/projects")}});
  function submit(e:FormEvent<HTMLFormElement>) {e.preventDefault();const form=new FormData(e.currentTarget);mutation.mutate(Object.fromEntries(form));}
  return <div className="content narrow"><PageHeader title="New project" description="Configure a source and its verification commands."/><form className="card form" onSubmit={submit}><FormField label="Project name" name="name" required placeholder="Acme API"/><FormField label="Description" name="description" placeholder="What does this project do?"/><div className="form-grid"><FormField label="Language" name="language" placeholder="Python"/><FormField label="Framework" name="framework" placeholder="FastAPI"/></div><FormField label="Repository URL" name="repository_url" placeholder="https://github.com/team/project"/><div className="form-grid"><FormField label="Test command" name="test_command" placeholder="pytest"/><FormField label="Lint command" name="lint_command" placeholder="ruff check ."/></div>{mutation.error&&<div className="error">{(mutation.error as Error).message}</div>}<div className="form-actions"><button type="button" className="secondary" onClick={()=>navigate(-1)}>Cancel</button><button className="primary" disabled={mutation.isPending}>{mutation.isPending?"Creating…":"Create project"}</button></div></form></div>;
}

function FormField(props:{label:string;name:string;required?:boolean;placeholder?:string}) {return <label className="field"><span>{props.label}</span><input {...props}/></label>}

function RunNew() {
  const navigate=useNavigate(); const qc=useQueryClient();
  const projects=useQuery({queryKey:["projects"],queryFn:()=>api<any[]>("/api/projects")});
  const mutation=useMutation({mutationFn:(body:any)=>api<any>("/api/runs",{method:"POST",body:JSON.stringify(body)}),onSuccess:(run)=>{qc.invalidateQueries({queryKey:["runs"]});navigate(`/runs/${run.id}`)}});
  function submit(e:FormEvent<HTMLFormElement>) {e.preventDefault();const form=new FormData(e.currentTarget);mutation.mutate({project_id:form.get("project_id"),title:form.get("title"),task_description:form.get("task_description"),acceptance_criteria:String(form.get("acceptance")||"").split("\n").filter(Boolean),constraints:String(form.get("constraints")||"").split("\n").filter(Boolean)});}
  return <div className="content narrow"><PageHeader title="New development run" description="Describe the task and define measurable acceptance criteria."/><form className="card form" onSubmit={submit}><label className="field"><span>Project</span><select name="project_id" required><option value="">Select a project</option>{projects.data?.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label><FormField label="Task title" name="title" required placeholder="Add user pagination"/><label className="field"><span>Task description</span><textarea name="task_description" required rows={5} placeholder="Describe the behavior to implement…"/></label><label className="field"><span>Acceptance criteria</span><textarea name="acceptance" rows={4} placeholder={"Returns a 200 response\nHandles invalid page values"}/><small>One criterion per line</small></label><label className="field"><span>Constraints</span><textarea name="constraints" rows={3} placeholder={"Preserve the existing API format"}/></label>{mutation.error&&<div className="error">{(mutation.error as Error).message}</div>}<div className="form-actions"><button type="button" className="secondary" onClick={()=>navigate(-1)}>Cancel</button><button className="primary" disabled={mutation.isPending}>{mutation.isPending?"Generating plan…":"Start planning"}</button></div></form></div>;
}

function Runs() {const {data,isLoading}=useQuery({queryKey:["runs"],queryFn:()=>api<any[]>("/api/runs")});return <div className="content"><PageHeader title="Agent runs" description="Inspect implementation workflows and their evidence."/><section className="card">{isLoading?<Skeleton/>:data?.length?<RunTable runs={data}/>:<Empty title="No agent runs" text="Start a run from a project."/>}</section></div>}

function RunDetail() {
  const {runId}=useParams(); const qc=useQueryClient();
  const navigate=useNavigate();
  const {data:run,isLoading}=useQuery({queryKey:["run",runId],queryFn:()=>api<any>(`/api/runs/${runId}`),refetchInterval:3000});
  const approve=useMutation({mutationFn:(decision:string)=>api(`/api/runs/${runId}/approval`,{method:"POST",body:JSON.stringify({decision,comment:""})}),onSuccess:()=>qc.invalidateQueries({queryKey:["run",runId]})});
  const execute=useMutation({mutationFn:()=>api<any>(`/api/runs/${runId}/execute`,{method:"POST"}),onSuccess:()=>qc.invalidateQueries({queryKey:["run",runId]})});
  const repair=useMutation({mutationFn:()=>api<any>(`/api/runs/${runId}/repair`,{method:"POST"}),onSuccess:()=>qc.invalidateQueries({queryKey:["run",runId]})});
  useEffect(() => {
    if (!runId) return;
    const events = new EventSource(`${API}/api/runs/${runId}/events`);
    events.onmessage = () => {
      qc.invalidateQueries({ queryKey:["run",runId] });
    };
    events.addEventListener("status", () => {
      qc.invalidateQueries({ queryKey:["run",runId] });
    });
    events.onerror = () => {
      qc.invalidateQueries({ queryKey:["run",runId] });
    };
    return () => events.close();
  }, [runId, qc]);
  if (isLoading) {
    return <div className="content"><Skeleton /></div>;
  }
  if (!run) {
    return <div className="content"><Empty title="Run not found" text="This run could not be found." /></div>;
  }
  const plan=run.plan;
  return <div className="content"><PageHeader title={run.title} description={`Run ${run.id.slice(0,8)} · Created ${new Date(run.created_at).toLocaleString()}`} action={<div className="header-actions"><StatusBadge status={run.status}/><button className="secondary" onClick={()=>navigate(`/runs/${runId}/changes`)}>Changes</button><button className="secondary" onClick={()=>navigate(`/runs/${runId}/tests`)}>Tests</button>{run.status==="Repairing"&&run.failure_code==="TEST_FAILURE"&&<button className="secondary" onClick={()=>repair.mutate()} disabled={repair.isPending}>Diagnose failure</button>}{(run.status==="Approved"||run.status==="Repairing")&&<button className="primary" onClick={()=>execute.mutate()} disabled={execute.isPending}><TestTube2 size={17}/>{execute.isPending?"Starting…":"Run implementation"}</button>}</div>}/>
    {repair.error&&<div className="error">{(repair.error as Error).message}</div>}
    {repair.data?.diagnosis&&<section className="card repair-diagnosis"><div><strong>Debugger diagnosis</strong><p>{repair.data.diagnosis.root_cause}</p></div><div><strong>Evidence</strong><ul>{repair.data.diagnosis.evidence.map((item:string,index:number)=><li key={`${index}-${item}`}>{item}</li>)}</ul></div><div><strong>Repair request</strong><p>{repair.data.diagnosis.repair_request}</p></div>{repair.data.stop_reason&&<p className="error">{repair.data.stop_reason}</p>}</section>}
    <div className="run-grid"><section className="card approval-card"><div className="card-head"><div><h2>Implementation plan</h2><p>Version {run.plan_version} · bound approval</p></div></div>{plan?<div className="plan"><h3>Objective</h3><p>{plan.objective}</p><h3>Impacted files</h3>{plan.impacted_files.length?<ul>{plan.impacted_files.map((x:string)=><li key={x}><code>{x}</code></li>)}</ul>:<p className="muted">No files identified</p>}<h3>Steps</h3><ol>{plan.steps.map((x:string)=><li key={x}>{x}</li>)}</ol><h3>Risks</h3><ul>{plan.risks.map((x:string)=><li key={x}>{x}</li>)}</ul><h3>Test strategy</h3><p>{plan.test_strategy}</p></div>:<Empty compact title="No plan" text="Planning has not produced a validated plan."/>}{run.status==="Awaiting Approval"&&<div className="approval-actions"><button className="secondary" onClick={()=>approve.mutate("changes_requested")}>Request changes</button><button className="danger" onClick={()=>approve.mutate("rejected")}>Reject</button><button className="primary" onClick={()=>approve.mutate("approved")}><CheckCircle2 size={17}/>Approve plan</button></div>}</section><aside className="card timeline-card"><div className="card-head"><div><h2>Workflow</h2><p>Server-authoritative status</p></div></div><Workflow status={run.status}/></aside></div>
  </div>;
}

function Workflow({status}:{status:string}) {const steps=["Draft","Planning","Awaiting Approval","Approved","Implementing","Testing","Repairing","Needs Attention","Completed"];return <div className="timeline">{steps.map((step,i)=><div className={status===step?"timeline-step current":i<steps.indexOf(status)? "timeline-step done":"timeline-step"} key={step}><CircleDot size={16}/><span>{step}</span></div>)}</div>}

function Approvals(){const runs=useQuery({queryKey:["runs"],queryFn:()=>api<any[]>("/api/runs")});const pending=runs.data?.filter(r=>r.status==="Awaiting Approval")||[];return <div className="content"><PageHeader title="Approvals" description="Review plan and high-impact action decisions."/><section className="card">{pending.length?<RunTable runs={pending}/>:<Empty title="No pending approvals" text="Plan approvals will appear here."/>}</section></div>}

function RunChanges() {
  const { runId } = useParams();
  const qc = useQueryClient();
  const [artifactError,setArtifactError]=useState("");
  const diff = useQuery({
    queryKey:["run-diff",runId],
    queryFn:()=>api<any>(`/api/runs/${runId}/diff`),
  });
  const patch = useMutation({
    mutationFn:(body:any)=>api(`/api/runs/${runId}/changes`,{
      method:"POST",
      body:JSON.stringify(body),
    }),
    onSuccess:()=>qc.invalidateQueries({queryKey:["run-diff",runId]}),
  });
  const generate = useMutation({
    mutationFn:()=>api<any>(`/api/runs/${runId}/developer`,{method:"POST"}),
    onSuccess:()=>qc.invalidateQueries({queryKey:["run-diff",runId]}),
  });
  function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    patch.mutate({
      file_path: form.get("file_path"),
      content: form.get("content"),
    });
  }
  async function downloadArtifact(file:any) {
    try {
      const token=localStorage.getItem("codelith_token");
      const response=await fetch(`${API}${file.download_url}`,{
        headers:token?{Authorization:`Bearer ${token}`}:{},
      });
      if(!response.ok) {
        const body=await response.json().catch(()=>({}));
        const detail=body.detail;
        throw new Error(typeof detail==="string"?detail:detail?.message||"Artifact download failed");
      }
      const url=URL.createObjectURL(await response.blob());
      const link=document.createElement("a");
      link.href=url;
      link.download=String(file.file_path).split("/").pop()||"artifact";
      link.click();
      window.setTimeout(()=>URL.revokeObjectURL(url),1000);
    } catch(error) {
      setArtifactError((error as Error).message);
    }
  }
  return <div className="content"><PageHeader title="Changes" description="Constrained patches inside the isolated run workspace." action={<button className="primary" onClick={()=>generate.mutate()} disabled={generate.isPending}>{generate.isPending?"Generating…":"Generate with Gemma"}</button>}/>{generate.data?.summary&&<div className="repair-feedback">{generate.data.summary}{generate.data.applied_files?.length?` · ${generate.data.applied_files.length} file(s) updated.`:""}</div>}{generate.error&&<div className="error">{(generate.error as Error).message}</div>}<div className="run-grid">
    {artifactError&&<div className="error">{artifactError}</div>}
    <form className="card form" onSubmit={submit}><h2>Apply patch</h2><FormField label="Relative file path" name="file_path" required placeholder="src/example.py"/><label className="field"><span>File content</span><textarea name="content" rows={12} required/></label>{patch.error&&<div className="error">{(patch.error as Error).message}</div>}<div className="form-actions"><button className="primary" disabled={patch.isPending}>{patch.isPending?"Applying…":"Apply constrained patch"}</button></div></form>
    <section className="card"><div className="card-head"><div><h2>Changed files</h2><p>Maximum 20 files</p></div></div>{diff.isLoading?<Skeleton/>:diff.data?.files?.length?<div className="changed-list">{diff.data.files.map((file:any)=><article key={file.file_path}><div className="project-icon"><img src="/codelith-logo.png" alt="" /></div><div><strong>{file.file_path}</strong><small>{file.additions} additions · {file.deletions} deletions</small></div><button type="button" className="secondary small-button" onClick={()=>downloadArtifact(file)}><Download size={15}/>Download</button></article>)}</div>:<Empty compact title="No changes" text="Apply a patch to create the first workspace change."/>}</section>
  </div></div>;
}

function RunTests() {
  const { runId } = useParams();
  const tests = useQuery({
    queryKey:["run-tests",runId],
    queryFn:()=>api<any[]>(`/api/runs/${runId}/tests`),
  });
  return <div className="content"><PageHeader title="Test evidence" description="Deterministic command results recorded by the Test Runner."/><section className="card">
    {tests.isLoading?<Skeleton/>:tests.data?.length?<div className="test-list">{tests.data.map(test=><article className="test-row" key={test.id}><div className="test-result-head"><StatusBadge status={test.status}/><span>Cycle {test.cycle_number}</span></div><div className="test-command"><span>Command</span><code>{test.command}</code></div><div className="test-stats"><span>Exit code <strong>{test.exit_code}</strong></span><span>Duration <strong>{test.duration_ms} ms</strong></span></div></article>)}</div>:<Empty title="No test evidence" text="Execute an approved run to record a real test result."/>}
  </section></div>;
}

function Integrations() {
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [activeTab, setActiveTab] = useState("MCP Servers");
  const [feedback, setFeedback] = useState("");
  const [approvalArguments, setApprovalArguments] = useState<Record<string, string>>({});
  const servers = useQuery({ queryKey:["mcp-servers"], queryFn:()=>api<any[]>("/api/mcp/servers") });
  const executions = useQuery({ queryKey:["mcp-executions"], queryFn:()=>api<any[]>("/api/mcp/executions") });
  const tools = useQuery({
    queryKey:["mcp-tools",servers.data?.map(server=>server.id).join(",")],
    enabled: Boolean(servers.data?.length),
    queryFn:async()=> {
      const lists = await Promise.all(
        (servers.data || []).map(server=>api<any[]>(`/api/mcp/servers/${server.id}/tools`))
      );
      return lists.flat();
    },
  });
  const permissions = useQuery({
    queryKey:["mcp-permissions",tools.data?.map(tool=>tool.id).join(",")],
    enabled:Boolean(tools.data?.length),
    queryFn:async()=> {
      const lists = await Promise.all(
        (tools.data || []).map(async tool=>({
          tool_id:tool.id,
          permissions:await api<any[]>(`/api/mcp/tools/${tool.id}/permissions`),
        }))
      );
      return lists.flatMap(item=>item.permissions.map(permission=>({...permission,tool_id:item.tool_id})));
    },
  });
  const createServer = useMutation({
    mutationFn:(body:any)=>api("/api/mcp/servers",{method:"POST",body:JSON.stringify(body)}),
    onSuccess:()=>{qc.invalidateQueries({queryKey:["mcp-servers"]});setShowForm(false);setFeedback("MCP server added.");},
    onError:(error)=>setFeedback((error as Error).message),
  });
  const serverAction = useMutation({
    mutationFn:({server,action}:{server:any;action:"connect"|"disconnect"|"discover"|"toggle"})=>{
      if(action==="toggle") {
        return api(`/api/mcp/servers/${server.id}`,{
          method:"PATCH",
          body:JSON.stringify({enabled:!server.enabled}),
        });
      }
      const route=action==="discover"
        ?`/api/mcp/servers/${server.id}/discover`
        :`/api/mcp/servers/${server.id}/${action}`;
      return api(route,{method:"POST",...(action==="discover"?{body:"{}"}:{})});
    },
    onSuccess:(_result,variables)=>{
      qc.invalidateQueries({queryKey:["mcp-servers"]});
      qc.invalidateQueries({queryKey:["mcp-tools"]});
      if(variables.action==="discover")setActiveTab("Available Tools");
      setFeedback(variables.action==="discover"?"Tool catalogue refreshed.":`MCP server ${variables.action==="toggle"?"updated":`${variables.action}ed`}.`);
    },
    onError:(error)=>setFeedback((error as Error).message),
  });
  const updateTool = useMutation({
    mutationFn:({tool,enabled}:{tool:any;enabled:boolean})=>api(`/api/mcp/tools/${tool.id}`,{
      method:"PATCH",
      body:JSON.stringify({enabled}),
    }),
    onSuccess:()=>{qc.invalidateQueries({queryKey:["mcp-tools"]});setFeedback("Tool status updated.");},
    onError:(error)=>setFeedback((error as Error).message),
  });
  const updatePermission = useMutation({
    mutationFn:({toolId,body}:{toolId:string;body:any})=>api(`/api/mcp/tools/${toolId}/permissions`,{
      method:"PUT",
      body:JSON.stringify(body),
    }),
    onSuccess:()=>{qc.invalidateQueries({queryKey:["mcp-permissions"]});setFeedback("Agent permission saved.");},
    onError:(error)=>setFeedback((error as Error).message),
  });
  const executeTool = useMutation({
    mutationFn:(request:any)=>api<any>(`/api/mcp/servers/${request.server_id}/tools/${request.tool_id}/execute`,{
      method:"POST",
      body:JSON.stringify({
        agent_name:request.agent_name,
        run_id:request.run_id||null,
        arguments:request.arguments,
      }),
    }),
    onSuccess:(execution,request)=>{
      qc.invalidateQueries({queryKey:["mcp-executions"]});
      if(execution.status==="Awaiting Approval") {
        setApprovalArguments(current=>({...current,[execution.id]:request.argumentsText}));
        setFeedback("Tool call is waiting for human approval.");
      } else {
        setFeedback(`Tool call ${execution.status.toLowerCase()}.`);
      }
    },
    onError:(error)=>setFeedback((error as Error).message),
  });
  const decideExecution = useMutation({
    mutationFn:({executionId,decision,args}:{executionId:string;decision:"approved"|"rejected";args:any})=>
      api<any>(`/api/mcp/executions/${executionId}/decision`,{
        method:"POST",
        body:JSON.stringify({decision,arguments:args}),
      }),
    onSuccess:(execution,variables)=>{
      qc.invalidateQueries({queryKey:["mcp-executions"]});
      setApprovalArguments(current=>{
        const next={...current};
        delete next[variables.executionId];
        return next;
      });
      setFeedback(`Tool call ${execution.status.toLowerCase()}.`);
    },
    onError:(error)=>setFeedback((error as Error).message),
  });
  function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    createServer.mutate({
      name:form.get("name"),
      description:form.get("description"),
      transport:form.get("transport"),
      endpoint_reference:form.get("endpoint_reference") || null,
      command:form.get("command") || null,
      arguments:String(form.get("arguments")||"").split("\n").map(value=>value.trim()).filter(Boolean),
      enabled:form.get("enabled")==="on",
    });
  }
  function submitToolExecution(e:FormEvent<HTMLFormElement>,tool:any) {
    e.preventDefault();
    const form=new FormData(e.currentTarget);
    const argumentsText=String(form.get("arguments")||"{}");
    try {
      const args=JSON.parse(argumentsText);
      if(!args||Array.isArray(args)||typeof args!=="object")throw new Error("Arguments must be a JSON object.");
      executeTool.mutate({
        server_id:tool.server_id,
        tool_id:tool.id,
        agent_name:String(form.get("agent_name")||""),
        run_id:String(form.get("run_id")||""),
        arguments:args,
        argumentsText,
      });
    } catch(error) {
      setFeedback((error as Error).message||"Arguments must be valid JSON.");
    }
  }
  function submitPermission(e:FormEvent<HTMLFormElement>,tool:any) {
    e.preventDefault();
    const form=new FormData(e.currentTarget);
    updatePermission.mutate({
      toolId:tool.id,
      body:{
        agent_name:String(form.get("agent_name")||"").trim(),
        permission_effect:form.get("permission_effect"),
        requires_approval:form.get("requires_approval")==="on",
        max_calls_per_run:Number(form.get("max_calls_per_run")||0),
      },
    });
  }
  return <div className="content"><PageHeader title="Integrations" description="Control MCP servers, tools and execution permissions."/><div className="integration-tabs">{["MCP Servers","Available Tools","Agent Permissions","Execution History"].map(tab=><button key={tab} className={activeTab===tab?"active":""} onClick={()=>setActiveTab(tab)}>{tab}</button>)}</div>
    {feedback&&<p className="integration-feedback" role="status">{feedback}<button type="button" aria-label="Dismiss message" onClick={()=>setFeedback("")}><X size={14}/></button></p>}
    {activeTab==="MCP Servers" && <>
      {showForm&&<form className="card form integration-form" onSubmit={submit}><h2>Add MCP server</h2><FormField label="Server name" name="name" required placeholder="Local repository tools"/><label className="field"><span>Description</span><textarea name="description" rows={3}/></label><label className="field"><span>Transport</span><select name="transport"><option value="stdio">Managed stdio</option><option value="streamable_http">Streamable HTTP</option><option value="sse">SSE</option></select></label><div className="form-grid"><FormField label="Stdio command" name="command" placeholder="node"/><FormField label="Remote endpoint" name="endpoint_reference" placeholder="https://server.example/mcp"/></div><label className="field"><span>Stdio arguments</span><textarea name="arguments" rows={3} placeholder={"server.js\n--readonly"}/><small>One argument per line</small></label><label className="check-field"><input type="checkbox" name="enabled"/>Enable after registration</label><div className="form-actions"><button type="button" className="secondary" onClick={()=>setShowForm(false)}>Cancel</button><button className="primary" disabled={createServer.isPending}>Save server</button></div></form>}
      <section className="card">{servers.isLoading?<Skeleton/>:servers.data?.length?<div className="server-list">{servers.data.map(server=><article className="server-row" key={server.id}><div className="project-icon"><Network size={18}/></div><div><strong>{server.name}</strong><small>{server.transport} · {server.connection_status}</small></div><div className="integration-controls"><StatusBadge status={server.enabled?"Enabled":"Disabled"}/><button type="button" className="secondary small-button" onClick={()=>serverAction.mutate({server,action:"toggle"})}>{server.enabled?"Disable":"Enable"}</button><button type="button" className="secondary small-button" disabled={!server.enabled||serverAction.isPending} onClick={()=>serverAction.mutate({server,action:server.connection_status==="Connected"?"disconnect":"connect"})}>{server.connection_status==="Connected"?"Disconnect":"Connect"}</button><button type="button" className="secondary small-button" disabled={!server.enabled||serverAction.isPending} onClick={()=>serverAction.mutate({server,action:"discover"})}>Discover</button></div></article>)}</div>:<Empty title="No MCP servers configured" text="Add an approved local or remote MCP server to enable discovered tools." action={<button className="primary" onClick={()=>setShowForm(true)}><Plus size={17}/>Add server</button>}/>}</section>
    </>}
    {activeTab==="Available Tools" && <section className="card">{tools.isLoading?<Skeleton/>:tools.data?.length?<div className="integration-catalog">{tools.data.map(tool=><article className="integration-item" key={tool.id}><div className="integration-item-head"><div><strong>{tool.tool_name}</strong><small>{tool.description||"No description"} · {tool.risk_level}</small></div><label className="check-field"><input type="checkbox" checked={tool.enabled} onChange={event=>updateTool.mutate({tool,enabled:event.target.checked})}/>Enabled</label></div><form className="integration-tool-form" onSubmit={event=>submitToolExecution(event,tool)}><label className="field"><span>Agent name</span><input name="agent_name" defaultValue="Developer" required/></label><label className="field"><span>Run ID (if budgeted)</span><input name="run_id" placeholder="Optional run ID"/></label><label className="field integration-arguments"><span>Arguments (JSON)</span><textarea name="arguments" rows={3} defaultValue="{}"/></label><button className="primary" disabled={!tool.enabled||executeTool.isPending}><Activity size={15}/>Run tool</button></form></article>)}</div>:<Empty title="No tools discovered" text="Enable a server and discover its tool catalogue."/>}</section>}
    {activeTab==="Agent Permissions" && <section className="card">{tools.isLoading||permissions.isLoading?<Skeleton/>:tools.data?.length?<div className="integration-catalog">{tools.data.map(tool=><article className="integration-item" key={tool.id}><div className="integration-item-head"><div><strong>{tool.tool_name}</strong><small>Configure an agent-specific allow rule. Tools are denied by default.</small></div></div><div className="permission-list">{permissions.data?.filter(permission=>permission.tool_id===tool.id).map(permission=><span key={permission.id}>{permission.agent_name}: {permission.permission_effect}{permission.requires_approval?" · approval required":""}{permission.max_calls_per_run?` · max ${permission.max_calls_per_run}/run`:""}</span>)}</div><form className="integration-permission-form" onSubmit={event=>submitPermission(event,tool)}><label className="field"><span>Agent</span><input name="agent_name" defaultValue="Developer" required/></label><label className="field"><span>Permission</span><select name="permission_effect"><option value="deny">Deny</option><option value="allow">Allow</option></select></label><label className="field"><span>Max calls per run</span><input name="max_calls_per_run" type="number" min="0" defaultValue="0"/></label><label className="check-field"><input type="checkbox" name="requires_approval"/>Require human approval</label><button className="primary" disabled={updatePermission.isPending}>Save permission</button></form></article>)}</div>:<Empty title="No tools available" text="Discover tools from a connected MCP server first."/>}</section>}
    {activeTab==="Execution History" && <section className="card">{executions.isLoading?<Skeleton/>:executions.data?.length?<div className="integration-catalog">{executions.data.map(execution=><article className="integration-item" key={execution.id}><div className="integration-item-head"><div><strong>{execution.requested_by_agent} · {execution.status}</strong><small>{execution.error_code||"No error"} · {new Date(execution.started_at).toLocaleString()}</small></div><StatusBadge status={execution.status}/></div><pre className="integration-json">{JSON.stringify(execution.arguments_redacted,null,2)}</pre>{execution.status==="Awaiting Approval"&&<form className="integration-approval-form" onSubmit={event=>{event.preventDefault();try{const args=JSON.parse(approvalArguments[execution.id]??JSON.stringify(execution.arguments_redacted));decideExecution.mutate({executionId:execution.id,decision:"approved",args});}catch(error){setFeedback((error as Error).message||"Arguments must be valid JSON.");}}}><label className="field"><span>Re-enter original arguments to approve (secrets are not stored)</span><textarea rows={3} value={approvalArguments[execution.id]??JSON.stringify(execution.arguments_redacted,null,2)} onChange={event=>setApprovalArguments(current=>({...current,[execution.id]:event.target.value}))}/></label><div className="form-actions"><button type="button" className="danger" disabled={decideExecution.isPending} onClick={()=>decideExecution.mutate({executionId:execution.id,decision:"rejected",args:{}})}>Reject</button><button className="primary" disabled={decideExecution.isPending}>Approve and execute</button></div></form>}</article>)}</div>:<Empty title="No executions" text="Tool calls and approval decisions will appear here."/>}</section>}
  </div>;
}

function Usage(){const usage=useQuery({queryKey:["usage"],queryFn:()=>api<any>("/api/usage")});return <div className="content"><PageHeader title="Usage" description="Model, duration and configured run limits."/><div className="metrics"><Metric title="Model calls" value={usage.data?.model_calls||0} icon={<Activity/>}/><Metric title="Output tokens" value={usage.data?.output_tokens||0} icon={<Boxes/>}/><Metric title="Elapsed seconds" value={usage.data?.elapsed_seconds||0} icon={<Gauge/>}/><Metric title="Completed runs" value={usage.data?.completed_runs||0} icon={<CheckCircle2/>}/></div><section className="card"><div className="card-head"><h2>Configured limits</h2></div><div className="limit-grid"><div><span>LLM calls</span><strong>20</strong></div><div><span>Repair cycles</span><strong>3</strong></div><div><span>Run duration</span><strong>15 min</strong></div></div></section></div>}

function Placeholder({title}:{title:string}) {
  const navigate=useNavigate();
  const qc=useQueryClient();
  const [selectedProjects,setSelectedProjects]=useState<Record<string,string>>({});
  const [selectedRuns,setSelectedRuns]=useState<Record<string,string>>({});
  const evaluations = useQuery({
    queryKey:["evaluations"],
    queryFn:()=>api<any[]>("/api/evaluations"),
    enabled:title==="Evaluations",
  });
  const projects = useQuery({
    queryKey:["projects"],
    queryFn:()=>api<any[]>("/api/projects"),
    enabled:title==="Evaluations",
  });
  const runs = useQuery({
    queryKey:["runs"],
    queryFn:()=>api<any[]>("/api/runs"),
    enabled:title==="Evaluations",
    refetchInterval:5000,
  });
  const startBenchmark=useMutation({
    mutationFn:(body:any)=>api<any>("/api/runs",{
      method:"POST",
      body:JSON.stringify(body),
    }),
    onSuccess:(run)=>{
      qc.invalidateQueries({queryKey:["runs"]});
      navigate(`/runs/${run.id}`);
    },
  });
  const recordEvidence=useMutation({
    mutationFn:({taskId,runId}:{taskId:string;runId:string})=>api(
      `/api/evaluations/${taskId}/record`,
      {method:"POST",body:JSON.stringify({run_id:runId})},
    ),
    onSuccess:()=>qc.invalidateQueries({queryKey:["evaluations"]}),
  });
  if (title === "Evaluations") {
    const error=startBenchmark.error||recordEvidence.error||evaluations.error||projects.error||runs.error;
    return <div className="content"><PageHeader title="Evaluations" description="Reproducible benchmark tasks backed by completed runs and recorded test results."/><section className="card">{evaluations.isLoading?<Skeleton/>:<div className="benchmark-list">{evaluations.data?.map(task=>{
      const taskRuns=(runs.data||[]).filter(run=>run.benchmark_task_id===task.task_id&&["Completed","Needs Attention"].includes(run.status));
      const projectId=selectedProjects[task.task_id]||"";
      const selectedProject=projects.data?.find(project=>project.id===projectId);
      const runId=selectedRuns[task.task_id]||"";
      return <article key={task.task_id}>
        <strong>{task.task_id}</strong>
        <div><h3>{task.name}</h3><p>{task.focus}</p><small>{task.run_id?`Run ${task.run_id.slice(0,8)} · test ${task.test_result_id?.slice(0,8)||"not linked"}`:"Create a benchmark run to collect test evidence."}</small></div>
        <StatusBadge status={task.status}/>
        <div className="benchmark-controls">
          <div className="benchmark-project-select"><label className="field"><span>Project for new run</span><select aria-label={`Project for ${task.task_id}`} value={projectId} onChange={event=>setSelectedProjects(current=>({...current,[task.task_id]:event.target.value}))}><option value="">Select a project</option>{projects.data?.map(project=><option key={project.id} value={project.id}>{project.name}{project.test_command?"":" — no test command"}</option>)}</select></label>{projectId&&!selectedProject?.test_command&&<small>Configure a test command before creating benchmark runs.</small>}</div>
          <button type="button" className="secondary small-button" disabled={!projectId||!selectedProject?.test_command?.trim()||startBenchmark.isPending} onClick={()=>startBenchmark.mutate({project_id:projectId,title:`${task.task_id}: ${task.name}`,task_description:`${task.name}. ${task.focus}. Implement the task and add focused tests.`,acceptance_criteria:["The requested behavior is implemented.","Focused tests pass."],benchmark_task_id:task.task_id})}>Start benchmark run</button>
          <label className="field"><span>Completed run</span><select aria-label={`Completed run for ${task.task_id}`} value={runId} onChange={event=>setSelectedRuns(current=>({...current,[task.task_id]:event.target.value}))}><option value="">Select a completed run</option>{taskRuns.map(run=><option key={run.id} value={run.id}>{run.title} · {run.status}</option>)}</select></label>
          <button type="button" className="primary small-button" disabled={!runId||recordEvidence.isPending} onClick={()=>recordEvidence.mutate({taskId:task.task_id,runId})}>Record test evidence</button>
        </div>
      </article>;
    })}</div>}{error&&<div className="error">{(error as Error).message}</div>}{!projects.isLoading&&!projects.error&&!projects.data?.length&&<div className="empty compact"><p>Create a project before starting a benchmark run.</p><button className="primary" onClick={()=>navigate("/projects/new")}>Create project</button></div>}</section></div>;
  }
  return <div className="content"><PageHeader title={title} description="Workspace configuration and security defaults."/><section className="card"><div className="settings-grid"><label className="field"><span>Hosted model</span><input value="Gemma" readOnly /></label><label className="field"><span>Default run limit</span><input value="15 minutes" readOnly /></label><label className="field"><span>Sandbox network</span><input value="Disabled" readOnly /></label><label className="field"><span>MCP policy</span><input value="Deny by default" readOnly /></label></div></section></div>;
}
function UsageRow({label,value,max}:{label:string,value:number,max:number}){return <div className="usage-row"><div><span>{label}</span><strong>{value}</strong></div><div className="meter"><span style={{width:`${Math.min(100,value/max*100)}%`}}/></div></div>}
function Empty({title,text,action,compact=false}:{title:string;text:string;action?:React.ReactNode;compact?:boolean}){return <div className={compact?"empty compact":"empty"}><div className="empty-icon"><CircleDot/></div><h3>{title}</h3><p>{text}</p>{action}</div>}
function Skeleton(){return <div className="skeleton-list"><div/><div/><div/></div>}

export default function App() {
  return <QueryClientProvider client={queryClient}><BrowserRouter><Shell/></BrowserRouter></QueryClientProvider>;
}
