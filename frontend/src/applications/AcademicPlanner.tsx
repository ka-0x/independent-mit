import { useEffect, useState } from "react";
import { useApi } from "../hooks/useApi";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Notice, PageHeader, Stat } from "../components/ui";

export default function AcademicPlanner() {
  const plans = useApi<any>("/academic-plans/");
  const terms = useApi<any>("/terms/");
  const courses = useApi<any>("/courses/?ordering=code");
  const [planId, setPlanId] = useState<number | null>(null);
  const [newName, setNewName] = useState("");
  const [addTerm, setAddTerm] = useState("");
  const [addCourse, setAddCourse] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const planList = results(plans.data);
  const active = planList.find((p: any) => p.id === planId) || planList[0] || null;
  const validation = useApi<any>(active ? `/academic-plans/${active.id}/validation/` : null, [active?.id, active?.updated_at]);

  useEffect(() => { if (!planId && planList.length) setPlanId(planList[0].id); }, [planList, planId]);
  useEffect(() => { if (!addTerm && results(terms.data).length) { const cur = results(terms.data).find((t: any) => t.is_current); setAddTerm(String(cur?.id || results(terms.data)[0].id)); } }, [terms.data]);

  const reloadAll = () => { plans.reload(); validation.reload(); };

  const createPlan = async () => {
    if (!newName.trim()) return;
    setBusy(true); setErr(null);
    try {
      const p = await api.post("/academic-plans/", { name: newName.trim() });
      setNewName(""); setPlanId(p.id); plans.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const addEntry = async () => {
    if (!active || !addCourse || !addTerm) return;
    setBusy(true); setErr(null); setMsg(null);
    try {
      await api.post("/plan-entries/", { plan: active.id, term: Number(addTerm), course: Number(addCourse) });
      setMsg("Course added to the plan.");
      reloadAll();
    } catch (e: any) { setErr(e.message.includes("must make a unique set") ? "This course is already in that term of the plan." : e.message); } finally { setBusy(false); }
  };

  const removeEntry = async (id: number) => { await api.del(`/plan-entries/${id}/`); reloadAll(); };
  const moveEntry = async (id: number, term: number) => { await api.patch(`/plan-entries/${id}/`, { term }); reloadAll(); };
  const duplicatePlan = async () => { if (!active) return; const p = await api.post(`/academic-plans/${active.id}/duplicate/`, { name: `${active.name} — alternative` }); plans.reload(); setPlanId(p.id); };
  const deletePlan = async () => { if (!active || !window.confirm(`Delete plan "${active.name}"?`)) return; await api.del(`/academic-plans/${active.id}/`); setPlanId(null); plans.reload(); };

  const v = validation.data;
  const termList = results(terms.data);

  return (
    <div>
      <PageHeader
        eyebrow="Application 03"
        title="Academic Planner"
        lede="Build a multi-semester plan across Fall, IAP, Spring and Summer. The planner checks prerequisite order and unit load, and feeds the Degree Audit."
      />
      <ErrorBox message={err || plans.error} />
      {msg && <Notice tone="success">{msg}</Notice>}

      <div className="grid grid-sidebar">
        <div className="stack">
          {!active && !plans.loading && (
            <Card><Empty title="No academic plan yet">Create your first plan below. There is no fixed four-year length: add only the terms you need.</Empty>
              <div className="row" style={{ justifyContent: "center" }}><input type="text" placeholder="Plan name (e.g. My Course 6-3 plan)" value={newName} onChange={(e) => setNewName(e.target.value)} style={{ maxWidth: 320 }} /><button className="btn btn-primary" disabled={busy} onClick={createPlan}>Create plan</button></div>
            </Card>
          )}

          {active && (
            <>
              <Card title={active.name} actions={<>
                <Badge tone="outline">{active.entries?.length || 0} courses</Badge>
                <button className="btn btn-sm" onClick={duplicatePlan}>Duplicate to compare</button>
                <button className="btn btn-sm btn-danger" onClick={deletePlan}>Delete</button>
              </>}>
                <div className="form-row-3" style={{ alignItems: "end" }}>
                  <Field label="Term"><select value={addTerm} onChange={(e) => setAddTerm(e.target.value)}>{termList.map((t: any) => <option key={t.id} value={t.id}>{t.name} ({t.kind}){t.is_current ? " · current" : ""}</option>)}</select></Field>
                  <Field label="Course"><select value={addCourse} onChange={(e) => setAddCourse(e.target.value)}><option value="">Choose a course…</option>{results(courses.data).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title} ({c.units}u)</option>)}</select></Field>
                  <div className="field"><button className="btn btn-primary" disabled={busy || !addCourse} onClick={addEntry}>Add to plan</button></div>
                </div>
                <p className="small" style={{ marginBottom: 0 }}>You can move a course to another term with the term selector on each entry. Violations update immediately.</p>
              </Card>

              {validation.loading && !v && <Loading />}
              {v && v.terms.map((t: any) => (
                <Card key={t.term_id} title={`${t.name} · ${t.code}`} actions={<><Badge tone="outline">{t.kind}</Badge><Badge tone="info">{t.units} units</Badge></>}>
                  {t.courses.length === 0 && <span className="small">No courses planned in this term.</span>}
                  {active.entries?.filter((e: any) => e.term === t.term_id).map((e: any) => (
                    <div key={e.id} className="row-between" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                      <div><span className="course-code">{e.course_code}</span> <b style={{ fontFamily: "var(--font-serif)" }}>{e.course_title}</b> <span className="small">· {e.units} units</span>
                        {v.violations.filter((x: any) => x.course === e.course_code && x.term === t.code).map((x: any, i: number) => (
                          <div key={i} className="req-note">⚠ {x.message}{x.same_term_only ? " (it is only planned in the same term)" : ""}</div>
                        ))}
                      </div>
                      <div className="row">
                        <select value={e.term} onChange={(ev) => moveEntry(e.id, Number(ev.target.value))} style={{ width: "auto" }} aria-label={`Move ${e.course_code} to term`}>
                          {termList.map((tt: any) => <option key={tt.id} value={tt.id}>{tt.code}</option>)}
                        </select>
                        <button className="btn btn-sm btn-danger" onClick={() => removeEntry(e.id)} aria-label={`Remove ${e.course_code}`}>Remove</button>
                      </div>
                    </div>
                  ))}
                </Card>
              ))}
            </>
          )}
        </div>

        <div className="stack">
          <Card title="Your plans">
            {planList.map((p: any) => (
              <button key={p.id} className={`exercise-item ${p.id === active?.id ? "active" : ""}`} onClick={() => setPlanId(p.id)}>
                <b>{p.name}</b><small>{p.entries?.length || 0} courses · updated {new Date(p.updated_at).toLocaleDateString()}</small>
              </button>
            ))}
            <div className="row" style={{ marginTop: 12 }}>
              <input type="text" placeholder="New plan name" value={newName} onChange={(e) => setNewName(e.target.value)} />
              <button className="btn btn-primary btn-sm" disabled={busy || !newName.trim()} onClick={createPlan}>New plan</button>
            </div>
          </Card>

          {v && (
            <>
              <div className="grid grid-2">
                <Stat label="Total units" value={v.total_units} plain />
                <Stat label="Planned courses" value={v.total_courses} />
              </div>
              <Card title="Validation">
                {v.violations.length === 0 ? <Notice tone="success">No prerequisite violations. Prerequisites are completed or planned in earlier terms.</Notice> : v.violations.map((x: any, i: number) => (
                  <div key={i} className="alert alert-error" style={{ marginBottom: 8 }}><div><strong>{x.course} ({x.term})</strong>{x.message}</div></div>
                ))}
                <dl className="kv" style={{ marginTop: 8 }}>
                  <dt>Expected completion</dt><dd>{v.expected_completion_term || "—"}</dd>
                  <dt>Units by term</dt><dd className="mono">{(v.terms || []).map((t: any) => `${t.code}: ${t.units}`).join(" · ") || "—"}</dd>
                </dl>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
