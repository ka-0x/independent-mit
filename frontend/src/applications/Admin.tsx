import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Notice, PageHeader, Stat, Tabs } from "../components/ui";

const ROLES = ["student", "professor", "teaching_assistant", "grader", "laboratory_instructor", "academic_advisor", "administrator"];
const KINDS = ["problem_set", "proof", "programming", "lab_report", "written", "project", "quiz", "midterm", "final", "practical"];

export default function Admin() {
  const { isAdmin, isStaff } = useAuth();
  const [tab, setTab] = useState(isAdmin ? "overview" : "assessment");
  const users = useApi<any>(isAdmin ? "/users/" : null);
  const roles = useApi<any>(isAdmin ? "/roles/" : null);
  const audits = useApi<any>(isAdmin ? "/audit-logs/" : null);
  const programmes = useApi<any>("/programmes/");
  const courses = useApi<any>("/courses/?ordering=code");
  const rubrics = useApi<any>("/rubrics/");
  const knowledge = useApi<any>("/knowledge-sources/");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [roleDraft, setRoleDraft] = useState<Record<number, string[]>>({});

  const [aForm, setAForm] = useState({ course: "", title: "", kind: "programming", description: "", instructions: "", max_points: "100", due_at: "", max_attempts: "3", submission_types: ["code"], language: "python", test_cases: "", rubric: "", time_limit_minutes: "" });
  const [kForm, setKForm] = useState({ course: "", title: "", kind: "notes", content: "", source_reference: "Original Independent MIT material" });

  const userList = results(users.data);
  const courseList = results(courses.data);

  const saveRoles = async (u: any) => {
    setErr(null); setMsg(null);
    try { await api.post(`/users/${u.id}/set_roles/`, { roles: roleDraft[u.id] ?? u.roles }); setMsg(`Roles updated for ${u.username}.`); users.reload(); }
    catch (e: any) { setErr(e.message); }
  };

  const toggleRole = (u: any, r: string) => {
    const current = roleDraft[u.id] ?? u.roles;
    setRoleDraft({ ...roleDraft, [u.id]: current.includes(r) ? current.filter((x: string) => x !== r) : [...current, r] });
  };

  const createAssessment = async () => {
    setBusy(true); setErr(null); setMsg(null);
    try {
      let test_cases: any = [];
      if (aForm.test_cases.trim()) { try { test_cases = JSON.parse(aForm.test_cases); } catch { throw new Error("Test cases must be valid JSON: a list of {name, stdin, expected, hidden}."); } }
      const payload: any = {
        course: Number(aForm.course), title: aForm.title, kind: aForm.kind, description: aForm.description, instructions: aForm.instructions,
        max_points: Number(aForm.max_points), max_attempts: Number(aForm.max_attempts), submission_types: aForm.submission_types,
        due_at: aForm.due_at ? new Date(aForm.due_at).toISOString() : null, language: aForm.language, test_cases,
      };
      if (aForm.rubric) payload.rubric = Number(aForm.rubric);
      if (aForm.time_limit_minutes) payload.time_limit_minutes = Number(aForm.time_limit_minutes);
      const created = await api.post("/assessments/", payload);
      setMsg(`Assessment "${created.title}" created and published. Enrolled students were notified.`);
      setAForm({ ...aForm, title: "", description: "", instructions: "", test_cases: "", due_at: "" });
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const createKnowledge = async () => {
    setBusy(true); setErr(null); setMsg(null);
    try {
      await api.post("/knowledge-sources/", { course: kForm.course ? Number(kForm.course) : null, title: kForm.title, kind: kForm.kind, content: kForm.content, source_reference: kForm.source_reference });
      setMsg("Knowledge source added. AI faculty agents can now cite it."); setKForm({ ...kForm, title: "", content: "" }); knowledge.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const toggleSubType = (t: string) => setAForm({ ...aForm, submission_types: aForm.submission_types.includes(t) ? aForm.submission_types.filter((x) => x !== t) : [...aForm.submission_types, t] });

  if (!isAdmin && !isStaff) {
    return (<div><PageHeader eyebrow="Administration" title="Admin Dashboard" /><Notice tone="warning"><strong>Access denied</strong>You need an academic staff or administrator role to use this dashboard.</Notice></div>);
  }

  const tabs = [
    ...(isAdmin ? [{ id: "overview", label: "Overview" }, { id: "users", label: "Users & roles" }, { id: "audit", label: "Audit log" }] : []),
    { id: "assessment", label: "Create assessment" },
    { id: "knowledge", label: "Knowledge sources" },
  ];

  return (
    <div>
      <PageHeader eyebrow="Administration" title="Admin Dashboard" lede="Manage accounts and roles, author assessments and course knowledge, review academic records, and inspect the audit trail." />
      <ErrorBox message={err} />
      {msg && <Notice tone="success">{msg}</Notice>}
      <Tabs active={tab} onChange={setTab} tabs={tabs} />

      {tab === "overview" && (
        <div className="grid grid-2">
          <Card title="Academic programmes">
            {results(programmes.data).map((p: any) => (
              <div key={p.id} style={{ padding: "10px 0", borderBottom: "1px solid var(--border)" }}>
                <b>{p.name}</b> <Badge tone="outline">{p.code}</Badge>
                <div className="small">{p.degree_type}</div>
                {p.versions.map((v: any) => <div key={v.id} className="small">Version <b className="mono">{v.version_code}</b> ({v.effective_year}) {v.is_active && <Badge tone="success">active</Badge>} — <span style={{ color: "var(--warning)" }}>{v.verification_status}</span> · {v.groups.length} groups</div>)}
              </div>
            ))}
            <Notice tone="info">To change curriculum requirements or import a verified catalogue, edit the JSON files in <code>academic_data/</code> and run <code>python manage.py seed_academic</code>, or use <Link to="/catalog">Catalog → Import catalogue JSON</Link>. Always create a new curriculum version instead of editing a historical one.</Notice>
          </Card>
          <div className="stack">
            <div className="grid grid-2">
              <Stat label="Courses" value={courseList.length} sub={`${courseList.filter((c: any) => !c.is_verified).length} unverified`} />
              <Stat label="Users" value={userList.length} sub={`${userList.filter((u: any) => u.is_active).length} active`} plain />
            </div>
            <Card title="Operational notes">
              <ul className="small">
                <li>Academic data lives only in the PostgreSQL/SQLite database. Other apps never keep copies.</li>
                <li>Grades and academic records are never deleted; revisions are stored with reasons.</li>
                <li>Use <code>infrastructure/scripts/backup.sh</code> to back up the database and media.</li>
                <li>Do not expose the server to the internet without HTTPS and strong credentials.</li>
              </ul>
            </Card>
          </div>
        </div>
      )}

      {tab === "users" && isAdmin && (
        <Card title="Users and roles" pad={false}>
          {users.loading && <Loading />}
          <div className="table-wrap"><table className="data">
            <thead><tr><th>User</th><th>Display name</th><th>Roles</th><th></th></tr></thead>
            <tbody>{userList.map((u: any) => (
              <tr key={u.id}>
                <td><b className="mono">{u.username}</b><div className="small">{u.email}</div></td>
                <td>{u.display_name}</td>
                <td><div className="row" style={{ gap: 8 }}>{ROLES.map((r) => <label key={r} className="small row" style={{ gap: 3 }}><input type="checkbox" checked={(roleDraft[u.id] ?? u.roles).includes(r)} onChange={() => toggleRole(u, r)} />{r.replace("_", " ")}</label>)}</div></td>
                <td><button className="btn btn-sm btn-primary" onClick={() => saveRoles(u)}>Save roles</button></td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="small" style={{ padding: "10px 16px" }}>Available roles: {results(roles.data).map((r: any) => r.name).join(", ")}. AI agents have no user account and never receive administrator rights.</div>
        </Card>
      )}

      {tab === "audit" && isAdmin && (
        <Card title="Audit log" pad={false}>
          {audits.loading && <Loading />}
          <div className="table-wrap"><table className="data">
            <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead>
            <tbody>{results(audits.data).slice(0, 100).map((l: any) => (
              <tr key={l.id}><td className="mono small">{new Date(l.created_at).toLocaleString()}</td><td>{l.actor_name}</td><td><Badge tone="outline">{l.action}</Badge></td><td className="mono small">{l.entity_type} {l.entity_id}</td><td className="mono small" style={{ maxWidth: 380, overflowWrap: "anywhere" }}>{JSON.stringify(l.detail)}</td></tr>
            ))}</tbody>
          </table></div>
          {results(audits.data).length === 0 && <Empty title="No audit entries yet" />}
        </Card>
      )}

      {tab === "assessment" && (
        <Card title="Create and publish an assessment">
          <div className="form-row-3">
            <Field label="Course"><select value={aForm.course} onChange={(e) => setAForm({ ...aForm, course: e.target.value })}><option value="">Choose a course…</option>{courseList.map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}</select></Field>
            <Field label="Title"><input type="text" value={aForm.title} onChange={(e) => setAForm({ ...aForm, title: e.target.value })} /></Field>
            <Field label="Type"><select value={aForm.kind} onChange={(e) => setAForm({ ...aForm, kind: e.target.value })}>{KINDS.map((k) => <option key={k} value={k}>{k.replace("_", " ")}</option>)}</select></Field>
          </div>
          <Field label="Description"><input type="text" value={aForm.description} onChange={(e) => setAForm({ ...aForm, description: e.target.value })} /></Field>
          <Field label="Instructions"><textarea value={aForm.instructions} onChange={(e) => setAForm({ ...aForm, instructions: e.target.value })} /></Field>
          <div className="form-row-3">
            <Field label="Max points"><input type="number" value={aForm.max_points} onChange={(e) => setAForm({ ...aForm, max_points: e.target.value })} /></Field>
            <Field label="Due date and time"><input type="datetime-local" value={aForm.due_at} onChange={(e) => setAForm({ ...aForm, due_at: e.target.value })} /></Field>
            <Field label="Max attempts"><input type="number" min={1} value={aForm.max_attempts} onChange={(e) => setAForm({ ...aForm, max_attempts: e.target.value })} /></Field>
          </div>
          <div className="form-row-3">
            <Field label="Rubric"><select value={aForm.rubric} onChange={(e) => setAForm({ ...aForm, rubric: e.target.value })}><option value="">Default rubric for this type</option>{results(rubrics.data).map((r: any) => <option key={r.id} value={r.id}>{r.course_code} — {r.title}</option>)}</select></Field>
            <Field label="Code language"><select value={aForm.language} onChange={(e) => setAForm({ ...aForm, language: e.target.value })}><option value="python">Python</option><option value="c">C</option><option value="cpp">C++</option><option value="riscv">RISC-V</option></select></Field>
            <Field label="Time limit in minutes (exams only)"><input type="number" value={aForm.time_limit_minutes} onChange={(e) => setAForm({ ...aForm, time_limit_minutes: e.target.value })} placeholder="e.g. 90" /></Field>
          </div>
          <Field label="Accepted submission types">
            <div className="row">{["code", "text", "pdf", "archive"].map((t) => <label key={t} className="small row" style={{ gap: 4 }}><input type="checkbox" checked={aForm.submission_types.includes(t)} onChange={() => toggleSubType(t)} />{t}</label>)}</div>
          </Field>
          <Field label="Automated test cases (JSON, optional)" hint='Example: [{"name":"add","stdin":"2 + 3\n","expected":"5"},{"name":"hidden case","stdin":"1 + 1\n","expected":"2","hidden":true}]. Tests run in the sandbox for submitted code.'>
            <textarea className="code" value={aForm.test_cases} onChange={(e) => setAForm({ ...aForm, test_cases: e.target.value })} placeholder='[{"name": "Simple addition", "stdin": "2 + 3\n", "expected": "5"}]' />
          </Field>
          <button className="btn btn-primary" disabled={busy || !aForm.course || !aForm.title || aForm.submission_types.length === 0} onClick={createAssessment}>{busy ? "Creating…" : "Create and publish assessment"}</button>
        </Card>
      )}

      {tab === "knowledge" && (
        <div className="grid grid-sidebar">
          <Card title="Add a knowledge source">
            <div className="form-row">
              <Field label="Course"><select value={kForm.course} onChange={(e) => setKForm({ ...kForm, course: e.target.value })}><option value="">General (no course)</option>{courseList.map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}</select></Field>
              <Field label="Kind"><select value={kForm.kind} onChange={(e) => setKForm({ ...kForm, kind: e.target.value })}>{["syllabus", "lecture", "notes", "textbook", "exercise", "policy"].map((k) => <option key={k} value={k}>{k}</option>)}</select></Field>
            </div>
            <Field label="Title"><input type="text" value={kForm.title} onChange={(e) => setKForm({ ...kForm, title: e.target.value })} /></Field>
            <Field label="Content" hint="Original material, or material whose licence permits use. Agents quote and cite this text."><textarea style={{ minHeight: 180 }} value={kForm.content} onChange={(e) => setKForm({ ...kForm, content: e.target.value })} /></Field>
            <Field label="Source reference"><input type="text" value={kForm.source_reference} onChange={(e) => setKForm({ ...kForm, source_reference: e.target.value })} /></Field>
            <button className="btn btn-primary" disabled={busy || !kForm.title || !kForm.content} onClick={createKnowledge}>{busy ? "Saving…" : "Add knowledge source"}</button>
          </Card>
          <Card title={`Existing sources (${results(knowledge.data).length})`} pad={false}>
            {knowledge.loading && <Loading />}
            {results(knowledge.data).map((k: any) => (
              <div key={k.id} style={{ padding: "10px 14px", borderBottom: "1px solid var(--border)" }}>
                <Badge tone="outline">{k.kind}</Badge> {k.course_code && <Badge tone="red">{k.course_code}</Badge>} {k.is_verified ? <Badge tone="success">verified</Badge> : <Badge tone="warning">unverified</Badge>}
                <b className="small" style={{ display: "block", marginTop: 4 }}>{k.title}</b>
                <div className="small">{k.source_reference}</div>
              </div>
            ))}
          </Card>
        </div>
      )}
    </div>
  );
}
