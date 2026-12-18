import { useState } from "react";
import { useApi } from "../hooks/useApi";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Notice, PageHeader, ProgressBar, Stat } from "../components/ui";

export default function Analytics() {
  const a = useApi<any>("/analytics/");
  const courses = useApi<any>("/courses/?ordering=code");
  const sessions = useApi<any>("/study-sessions/");
  const [form, setForm] = useState({ course: "", minutes: "60", focus: "problem_set", notes: "", started_at: new Date().toISOString().slice(0, 16) });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const d = a.data;

  const logStudy = async () => {
    setBusy(true); setErr(null); setMsg(null);
    try {
      await api.post("/study-sessions/", { course: form.course ? Number(form.course) : null, minutes: Number(form.minutes), focus: form.focus, notes: form.notes, started_at: new Date(form.started_at).toISOString() });
      setMsg("Study session recorded."); setForm({ ...form, minutes: "60", notes: "" });
      a.reload(); sessions.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const removeSession = async (id: number) => { await api.del(`/study-sessions/${id}/`); a.reload(); sessions.reload(); };

  return (
    <div>
      <PageHeader eyebrow="Application 12 — Course Intelligence" title="Performance Analytics" lede="Where you are strong, where you struggle, how much work remains, and what to revise next. Mastery comes only from graded assessment evidence — never from lecture completion." />
      <ErrorBox message={err || a.error} onRetry={a.reload} />
      {msg && <Notice tone="success">{msg}</Notice>}
      {a.loading && !d && <Loading />}

      {d && (
        <>
          <div className="grid grid-4" style={{ marginBottom: 18 }}>
            <Stat label="Study time recorded" value={`${Math.round(d.study.total_minutes / 60)}h`} sub={`${d.study.total_minutes} minutes total`} />
            <Stat label="Weak topics" value={d.weak_topics.length} sub="Mastery below 70% on graded evidence" plain />
            <Stat label="Strong topics" value={d.strong_topics.length} sub="Mastery 85% or higher" />
            <Stat label="Degree progress" value={`${d.degree_progress.progress_percent ?? 0}%`} sub={`${d.degree_progress.completed_units} units completed · ${d.degree_progress.remaining_units} remaining`} plain />
          </div>

          <div className="grid grid-sidebar">
            <div className="stack">
              <Card title="Advisor recommendations">
                {d.recommendations.map((r: any, i: number) => (
                  <div key={i} style={{ padding: "10px 0", borderBottom: "1px solid var(--border)" }}>
                    <div className="row" style={{ gap: 8 }}><Badge tone={r.priority === "high" ? "error" : r.priority === "medium" ? "warning" : "info"}>{r.priority}</Badge><b>{r.title}</b>{r.course && <Badge tone="outline">{r.course}</Badge>}</div>
                    <p className="small" style={{ margin: "4px 0 0" }}>{r.detail}</p>
                  </div>
                ))}
              </Card>

              <Card title="Course performance" pad={false}>
                {d.courses.length === 0 && <Empty title="No course data yet">Register for a course and submit assessments to see performance.</Empty>}
                {d.courses.length > 0 && (
                  <div className="scroll-x"><table className="data">
                    <thead><tr><th>Course</th><th className="num">Assessment average</th><th className="num">Graded / final</th><th className="num">Learning progress</th><th className="num">Study time</th><th className="num">Late</th></tr></thead>
                    <tbody>{d.courses.map((c: any) => (
                      <tr key={c.code}>
                        <td><b className="mono">{c.code}</b><div className="small">{c.title}</div></td>
                        <td className="num"><b>{c.assessment_average != null ? `${c.assessment_average}%` : "—"}</b></td>
                        <td className="num">{c.assessments_graded} / {c.assessments_finalized}</td>
                        <td className="num">{c.learning_progress.percent}% <span className="small">({c.learning_progress.completed}/{c.learning_progress.total})</span></td>
                        <td className="num">{c.actual_study_minutes} min <span className="small">/ ~{c.estimated_remaining_minutes} min left</span></td>
                        <td className="num">{c.late_submissions}</td>
                      </tr>
                    ))}</tbody>
                  </table></div>
                )}
              </Card>

              <Card title="Topic mastery (from graded evidence)">
                {d.mastery.length === 0 && <Empty title="No mastery evidence yet">Submit a graded assessment for a course that has learning outcomes. Mastery is computed from those grades only.</Empty>}
                {d.mastery.map((m: any, i: number) => (
                  <div key={i} style={{ marginBottom: 12 }}>
                    <div className="row-between small"><span><b className="mono">{m.course} {m.outcome}</b> — {m.description}</span><span className="mono">{Math.round(m.score)}%</span></div>
                    <ProgressBar value={Number(m.score)} tone={m.score >= 85 ? "success" : m.score >= 70 ? "info" : "warning"} />
                    <div className="small" style={{ marginTop: 2 }}>From {m.assessments_counted} graded assessment(s): {(m.evidence || []).map((e: any) => `${e.assessment} (${e.percentage}%)`).join(", ")}</div>
                  </div>
                ))}
              </Card>

              <Card title="Examination performance" pad={false}>
                {d.exams.length === 0 ? <Empty title="No examination results yet" /> : (
                  <div className="table-wrap"><table className="data">
                    <thead><tr><th>Course</th><th>Examination</th><th>Type</th><th className="num">Attempt</th><th className="num">Score</th><th>Status</th></tr></thead>
                    <tbody>{d.exams.map((e: any, i: number) => (
                      <tr key={i}><td className="mono">{e.course}</td><td>{e.exam}</td><td>{e.kind}</td><td className="num">{e.attempt}</td><td className="num"><b>{e.percentage}%</b> ({e.letter})</td><td>{e.finalized ? <Badge tone="success">Finalized</Badge> : <Badge tone="warning">Awaiting finalization</Badge>}</td></tr>
                    ))}</tbody>
                  </table></div>
                )}
              </Card>
            </div>

            <div className="stack">
              <Card title="Log a study session">
                <ErrorBox message={err} />
                <Field label="Course"><select value={form.course} onChange={(e) => setForm({ ...form, course: e.target.value })}><option value="">General study</option>{results(courses.data).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}</select></Field>
                <div className="form-row">
                  <Field label="Minutes"><input type="number" min={1} max={1440} value={form.minutes} onChange={(e) => setForm({ ...form, minutes: e.target.value })} /></Field>
                  <Field label="Focus"><select value={form.focus} onChange={(e) => setForm({ ...form, focus: e.target.value })}>{["lecture", "reading", "problem_set", "lab", "revision", "exam_prep", "other"].map((f) => <option key={f} value={f}>{f.replace("_", " ")}</option>)}</select></Field>
                </div>
                <Field label="Started at"><input type="datetime-local" value={form.started_at} onChange={(e) => setForm({ ...form, started_at: e.target.value })} /></Field>
                <Field label="Notes"><input type="text" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="What did you work on?" /></Field>
                <button className="btn btn-primary" disabled={busy || !form.started_at} onClick={logStudy}>{busy ? "Saving…" : "Record study session"}</button>
              </Card>

              <Card title="Study time by focus">
                {d.study.by_focus.length === 0 ? <span className="small">No study sessions recorded yet.</span> : d.study.by_focus.map((f: any) => (
                  <div key={f.focus} style={{ marginBottom: 8 }}>
                    <div className="row-between small"><span>{f.focus.replace("_", " ")}</span><span className="mono">{f.minutes} min</span></div>
                    <ProgressBar value={d.study.total_minutes ? 100 * f.minutes / d.study.total_minutes : 0} tone="info" />
                  </div>
                ))}
              </Card>

              <Card title="Recent study sessions" pad={false}>
                {results(sessions.data).length === 0 && <Empty title="No sessions yet" />}
                {results(sessions.data).slice(0, 10).map((s: any) => (
                  <div key={s.id} className="row-between" style={{ padding: "8px 14px", borderBottom: "1px solid var(--border)", fontSize: "var(--text-xs)" }}>
                    <span><b className="mono">{s.course_code || "General"}</b> · {s.minutes} min · {s.focus.replace("_", " ")}<div className="small">{new Date(s.started_at).toLocaleString()}{s.notes ? ` — ${s.notes}` : ""}</div></span>
                    <button className="link-btn small" onClick={() => removeSession(s.id)}>Delete</button>
                  </div>
                ))}
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
