import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { Badge, Card, Empty, ErrorBox, Loading, Notice, PageHeader, ProgressBar, Stat } from "../components/ui";

export default function DegreeAudit() {
  const [curriculum, setCurriculum] = useState("");
  const audit = useApi<any>(`/degree-audit/${curriculum ? `?curriculum=${curriculum}` : ""}`, [curriculum]);
  const a = audit.data;

  if (audit.loading && !a) return <Loading label="Running degree audit…" />;
  if (audit.error) return <ErrorBox message={audit.error} onRetry={audit.reload} />;
  if (!a) return null;

  if (!a.curriculum_version) {
    return (
      <div>
        <PageHeader eyebrow="Application 02" title="Degree Audit" />
        <Notice tone="warning"><strong>No curriculum configured</strong>{a.summary?.message} An administrator must import a curriculum version in the Admin dashboard.</Notice>
      </div>
    );
  }

  const tone = (ok: boolean, partial = false) => (ok ? "success" : partial ? "warning" : "error");

  return (
    <div>
      <PageHeader
        eyebrow="Application 02"
        title="Degree Audit"
        lede="Requirement satisfaction is computed by the curriculum rules engine from your completed records. A course never satisfies a requirement unless a rule says so."
        actions={
          <select value={curriculum} onChange={(e) => setCurriculum(e.target.value)} style={{ width: "auto" }} aria-label="Curriculum version">
            <option value="">Active version</option>
            {(a.available_curriculum_versions || []).map((v: any) => <option key={v.id} value={v.id}>{v.version_code} ({v.effective_year}){v.is_active ? " · active" : ""}</option>)}
          </select>
        }
      />

      <Notice tone="warning">
        <strong>{a.programme.name}</strong>
        Curriculum version <b>{a.curriculum_version.version_code}</b> — {a.curriculum_version.verification_status}. {a.programme.degree_type}.
      </Notice>

      <div className="grid grid-4" style={{ marginBottom: 20 }}>
        <Stat label="Requirements satisfied" value={`${a.summary.requirements_satisfied}/${a.summary.requirements_total}`} sub={`${a.summary.progress_percent}% of requirements`} />
        <Stat label="Completed units" value={a.summary.completed_units} sub={`${a.summary.completed_courses.length} completed courses`} plain />
        <Stat label="Required units (rules)" value={a.summary.required_units} sub={`${a.summary.remaining_units} units remaining`} />
        <Stat label="Prerequisite violations" value={a.violations.length} sub={a.violations.length ? "See below" : "None detected"} plain />
      </div>
      <div style={{ marginBottom: 20 }}><ProgressBar value={a.summary.progress_percent} /></div>

      {a.violations.length > 0 && (
        <Card title="Prerequisite sequence violations">
          {a.violations.map((v: any, i: number) => (
            <div key={i} className="alert alert-error" style={{ marginBottom: 8 }}>
              <div><strong>{v.course} — {v.course_title}</strong>{v.message} {v.term && <span className="small">(term: {v.term})</span>}</div>
            </div>
          ))}
        </Card>
      )}

      <div className="grid grid-sidebar" style={{ marginTop: 20 }}>
        <div>
          {a.groups.map((g: any) => (
            <div className="audit-group" key={g.code}>
              <div className="audit-group-head">
                <div>
                  <h3>{g.name}</h3>
                  <div className="small">{g.category_label}{g.min_units ? ` · minimum ${g.min_units} units` : ""}{g.description ? ` · ${g.description}` : ""}</div>
                </div>
                <Badge tone={tone(g.satisfied)}>{g.satisfied ? "Satisfied" : `${g.earned_units} units earned`}</Badge>
              </div>
              {g.requirements.length === 0 && <div className="req-row small">No requirements defined in this group.</div>}
              {g.requirements.map((r: any) => (
                <div className="req-row" key={r.requirement_code + r.label}>
                  <div className="req-title">
                    <Badge tone={tone(r.satisfied, r.partial)}>{r.satisfied ? "Satisfied" : r.partial ? "Partial" : "Outstanding"}</Badge>
                    <span>{r.label}</span>
                    <span className="small mono">{r.kind === "units_from_set" || r.kind === "elective_units" || r.kind === "total_units" ? `${r.earned_units}/${r.min_units} units` : ""}</span>
                  </div>
                  {r.detail?.length > 0 && (
                    <div className="req-courses">
                      {r.detail.map((d: any, i: number) => d.summary ? <span key={i} className="small">{d.summary}</span> : (
                        <Badge key={i} tone={d.status === "satisfied" ? "success" : d.status === "in_progress" ? "info" : d.status === "outstanding" ? "outline" : "outline"}>
                          <span className="mono">{d.course}</span> {d.title ? `— ${d.title}` : ""} {d.status === "in_progress" ? "(in progress)" : d.status === "outstanding" ? "(outstanding)" : d.units ? `(${d.units} u)` : ""}
                        </Badge>
                      ))}
                    </div>
                  )}
                  {r.notes.map((n: string, i: number) => <div className="req-note" key={i}>{n}</div>)}
                </div>
              ))}
            </div>
          ))}
        </div>

        <div className="stack">
          <Card title="Outstanding requirements">
            {a.summary.outstanding.length === 0 ? <Empty title="All requirements satisfied">Nothing outstanding in this curriculum version.</Empty> : a.summary.outstanding.map((o: any, i: number) => (
              <div key={i} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                <Badge tone="outline">{o.category.replace("_", " ")}</Badge>
                <div style={{ fontSize: "var(--text-sm)", marginTop: 4 }}>{o.requirement}</div>
                {o.outstanding_courses?.length > 0 && <div className="small mono">Needs: {o.outstanding_courses.join(", ")}</div>}
                {o.remaining_units > 0 && <div className="small">{o.remaining_units} units remaining</div>}
              </div>
            ))}
          </Card>
          <Card title="Completed courses">
            {a.summary.completed_courses.length === 0 ? <Empty title="No completed courses recorded" /> : a.summary.completed_courses.map((c: any, i: number) => (
              <div key={i} className="row-between" style={{ padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
                <span><span className="mono">{c.code}</span> <span className="small">{c.title}</span></span>
                <span className="small mono">{c.score != null ? `${c.score}%` : "—"} · {c.units}u</span>
              </div>
            ))}
            <div style={{ marginTop: 10 }}><Link className="btn btn-sm" to="/transcript">Open transcript</Link></div>
          </Card>
          <Card title="In progress">
            {a.summary.in_progress_courses.length === 0 ? <span className="small">No courses marked in progress.</span> : a.summary.in_progress_courses.map((c: any, i: number) => (
              <div key={i} style={{ padding: "4px 0" }}><span className="mono">{c.code}</span> <span className="small">{c.title}</span></div>
            ))}
          </Card>
        </div>
      </div>
    </div>
  );
}
