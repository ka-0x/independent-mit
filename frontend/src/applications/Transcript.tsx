import { useState } from "react";
import { useApi } from "../hooks/useApi";
import { api, apiBase, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Notice, PageHeader } from "../components/ui";

export default function Transcript() {
  const tr = useApi<any>("/transcript/");
  const terms = useApi<any>("/terms/");
  const reports = useApi<any>("/semester-reports/");
  const [termId, setTermId] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [openReport, setOpenReport] = useState<any>(null);

  const data = tr.data;

  const downloadPdf = async () => {
    try {
      const res = await fetch(`${apiBase()}/transcript.pdf`, { headers: { Authorization: `Bearer ${JSON.parse(localStorage.getItem("imit_tokens") || "{}").access}` } });
      if (!res.ok) throw new Error("Download failed");
      const blob = await res.blob(); const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = "independent-mit-transcript.pdf"; a.click(); URL.revokeObjectURL(url);
    } catch (e: any) { setErr(e.message); }
  };

  const generateReport = async () => {
    if (!termId) { setErr("Choose a term first."); return; }
    setBusy(true); setErr(null); setMsg(null);
    try { const r = await api.post("/semester-reports/generate/", { term: Number(termId) }); setMsg("Semester report generated."); setOpenReport(r); reports.reload(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Application 10 — Academic Records"
        title="Academic Transcript"
        lede="Your complete independent academic history. Records are separated by origin, and every entry states that it is an independent result."
        actions={<><button className="btn" onClick={downloadPdf}>Download PDF transcript</button></>}
      />
      <ErrorBox message={err || tr.error} onRetry={tr.reload} />
      {msg && <Notice tone="success">{msg}</Notice>}
      {tr.loading && <Loading />}

      {data && (
        <div className="transcript-doc" style={{ marginBottom: 20 }}>
          <div className="row-between" style={{ alignItems: "flex-start" }}>
            <div>
              <div className="eyebrow" style={{ color: "var(--imit-cardinal)", fontWeight: 700, letterSpacing: "0.16em", fontSize: "0.7rem", textTransform: "uppercase" }}>Independent MIT</div>
              <h2 style={{ margin: "4px 0" }}>Independent Academic Transcript</h2>
              <div className="small">Generated {new Date(data.generated_at).toLocaleString()}</div>
            </div>
            <span className="transcript-seal">Independent record · not an official MIT transcript</span>
          </div>
          <hr />
          <div className="grid grid-2">
            <dl className="kv">
              <dt>Student</dt><dd>{data.student.name}</dd>
              <dt>Student number</dt><dd className="mono">{data.student.student_number || "—"}</dd>
            </dl>
            <dl className="kv">
              <dt>Programme</dt><dd>{data.programme?.name || "No programme selected"}</dd>
              <dt>Programme code</dt><dd className="mono">{data.programme?.code || "—"}</dd>
            </dl>
          </div>
          <Notice tone="warning">{data.disclaimer}</Notice>

          <div className="grid grid-4" style={{ marginBottom: 16 }}>
            <div><div className="small">Courses completed</div><b style={{ fontSize: "1.3rem", fontFamily: "var(--font-serif)" }}>{data.summary.total_courses_completed}</b></div>
            <div><div className="small">Units completed</div><b style={{ fontSize: "1.3rem", fontFamily: "var(--font-serif)" }}>{data.summary.total_units_completed}</b></div>
            <div><div className="small">Independent unit-weighted average</div><b style={{ fontSize: "1.3rem", fontFamily: "var(--font-serif)" }}>{data.summary.independent_unit_weighted_average != null ? `${data.summary.independent_unit_weighted_average}%` : "—"}</b></div>
            <div><div className="small">In progress</div><b style={{ fontSize: "1.3rem", fontFamily: "var(--font-serif)" }}>{data.summary.in_progress_courses}</b></div>
          </div>

          <div className="table-wrap">
            <table className="data">
              <thead><tr><th>Term</th><th>Course</th><th>Title</th><th className="num">Units</th><th className="num">Score</th><th>Grade</th><th>Status</th><th>Origin / type</th></tr></thead>
              <tbody>
                {data.records.length === 0 && <tr><td colSpan={8}><Empty title="No academic records yet">Complete a course or add a supplementary mastery record to build your transcript.</Empty></td></tr>}
                {data.records.map((r: any) => (
                  <tr key={r.id}>
                    <td className="mono">{r.term_code || "—"}</td><td className="mono"><b>{r.course_code}</b></td><td>{r.course_title}</td>
                    <td className="num">{Number(r.units)}</td><td className="num">{r.score != null ? `${Number(r.score).toFixed(1)}%` : "—"}</td><td className="mono">{r.letter_grade || "—"}</td>
                    <td><Badge tone={r.status === "completed" ? "success" : r.status === "in_progress" ? "info" : "outline"}>{r.status.replace("_", " ")}</Badge></td>
                    <td className="small">{r.record_type_label}{r.source_reference ? ` — ${r.source_reference}` : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <hr />
          <div className="small"><b>Record origins tracked separately:</b> {Object.entries(data.summary.by_record_type || {}).map(([k, v]: any) => `${k.replace(/_/g, " ")}: ${v.count} course(s), ${v.units} units`).join(" · ")}</div>
        </div>
      )}

      <div className="grid grid-sidebar">
        <Card title="Semester reports" pad={false}>
          {results(reports.data).length === 0 && <Empty title="No semester reports generated">Generate a report for any term to capture assessment averages, learning progress and submissions at that time.</Empty>}
          {results(reports.data).map((r: any) => (
            <div key={r.id} className="row-between" style={{ padding: "10px 16px", borderBottom: "1px solid var(--border)" }}>
              <div><b>{r.term_code}</b> <span className="small">· generated {new Date(r.generated_at).toLocaleString()}</span><div className="small">Average: {r.summary?.overall_average != null ? `${r.summary.overall_average}%` : "—"} · Units: {r.summary?.total_units}</div></div>
              <button className="btn btn-sm" onClick={() => setOpenReport(r)}>View</button>
            </div>
          ))}
        </Card>
        <Card title="Generate semester report">
          <Field label="Term"><select value={termId} onChange={(e) => setTermId(e.target.value)}><option value="">Choose a term…</option>{results(terms.data).map((t: any) => <option key={t.id} value={t.id}>{t.name} ({t.code})</option>)}</select></Field>
          <button className="btn btn-primary" disabled={busy} onClick={generateReport}>{busy ? "Generating…" : "Generate report"}</button>
        </Card>
      </div>

      {openReport && (
        <Card title={`Semester report — ${openReport.term_code}`} className="" >
          <button className="btn btn-sm" style={{ marginBottom: 10 }} onClick={() => setOpenReport(null)}>Close report</button>
          <div className="small" style={{ marginBottom: 10 }}>Generated {new Date(openReport.generated_at).toLocaleString()} · note: {openReport.summary?.note}</div>
          <div className="table-wrap"><table className="data">
            <thead><tr><th>Course</th><th>Title</th><th className="num">Units</th><th className="num">Average</th><th className="num">Graded</th><th className="num">Activities</th><th>Status</th></tr></thead>
            <tbody>{(openReport.summary?.courses || []).map((c: any) => (
              <tr key={c.course}><td className="mono">{c.course}</td><td>{c.title}</td><td className="num">{c.units}</td><td className="num">{c.average_percent != null ? `${c.average_percent}%` : "—"}</td><td className="num">{c.assessments_graded}</td><td className="num">{c.learning_progress_percent}%</td><td>{c.status}</td></tr>
            ))}</tbody>
          </table></div>
        </Card>
      )}
    </div>
  );
}
