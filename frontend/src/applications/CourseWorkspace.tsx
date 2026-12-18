import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api, downloadMedia } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Modal, Notice, PageHeader, ProgressBar, Tabs } from "../components/ui";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default function CourseWorkspace() {
  const { id } = useParams();
  const ws = useApi<any>(`/courses/${id}/workspace/`, [id]);
  const [tab, setTab] = useState("overview");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [resOpen, setResOpen] = useState(false);
  const [resForm, setResForm] = useState({ title: "", kind: "link", url: "", file: null as File | null });
  const [annOpen, setAnnOpen] = useState(false);
  const [annForm, setAnnForm] = useState({ title: "", body: "" });
  const [busy, setBusy] = useState(false);

  const d = ws.data;
  if (ws.loading && !d) return <Loading label="Opening course workspace…" />;
  if (ws.error || !d) return <ErrorBox message={ws.error || "Course not found"} onRetry={ws.reload} />;
  const c = d.course;

  const toggleActivity = async (a: any) => {
    setErr(null);
    try { await api.post(`/activities/${a.id}/${a.completed ? "uncomplete" : "complete"}/`); ws.reload(); }
    catch (e: any) { setErr(e.message); }
  };

  const uploadResource = async () => {
    setBusy(true); setErr(null);
    try {
      if (resForm.file) {
        const fd = new FormData();
        fd.append("course", String(c.id)); fd.append("title", resForm.title); fd.append("kind", resForm.kind === "link" ? "document" : resForm.kind);
        fd.append("file", resForm.file);
        await api.upload("/resources/", fd);
      } else {
        await api.post("/resources/", { course: c.id, title: resForm.title, kind: resForm.kind === "link" ? "link" : resForm.kind, url: resForm.url });
      }
      setResOpen(false); setResForm({ title: "", kind: "link", url: "", file: null }); setMsg("Resource added. Enrolled students were notified."); ws.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const postAnnouncement = async () => {
    setBusy(true); setErr(null);
    try { await api.post("/announcements/", { course: c.id, title: annForm.title, body: annForm.body, author_name: "Course staff" }); setAnnOpen(false); setAnnForm({ title: "", body: "" }); ws.reload(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const allLectures = [...d.modules.flatMap((m: any) => m.lectures.map((l: any) => ({ ...l, moduleTitle: m.title }))), ...(d.unassigned_lectures || [])];
  const allReadings = [...d.modules.flatMap((m: any) => m.readings.map((r: any) => ({ ...r, moduleTitle: m.title }))), ...(d.unassigned_readings || [])];

  return (
    <div>
      <PageHeader
        eyebrow={`${c.code} · ${c.department}`}
        title={c.title}
        lede={c.description}
        actions={<>
          <Link className="btn" to="/courses">← My Courses</Link>
          <Link className="btn" to={`/catalog/${c.id}`}>Catalog entry</Link>
          {d.can_manage && <button className="btn" onClick={() => { setResOpen(true); setErr(null); }}>+ Add resource</button>}
          {d.can_manage && <button className="btn" onClick={() => setAnnOpen(true)}>+ Announcement</button>}
        </>}
      />
      <ErrorBox message={err || ws.error} onRetry={ws.reload} />
      {msg && <Notice tone="success">{msg}</Notice>}
      {!c.is_verified && <Notice tone="warning"><strong>UNVERIFIED course content</strong>{c.source_reference}. Content origin: {c.content_origin === "independent" ? "independent original material" : "unverified placeholder"}.</Notice>}

      <div className="row" style={{ marginBottom: 14 }}>
        <Badge tone="mono">{c.units} units</Badge>
        <Badge tone="outline">{c.licence}</Badge>
        {d.enrolments.map((e: any) => <Badge key={e.id} tone={e.status === "completed" ? "success" : "info"}>{e.status} · {e.term_code} §{e.section}</Badge>)}
        <span className="spacer" />
        <span className="small mono">Activities {d.progress.activities_completed}/{d.progress.activities_total}</span>
        <div style={{ width: 160 }}><ProgressBar value={d.progress.activities_total ? 100 * d.progress.activities_completed / d.progress.activities_total : 0} tone="info" /></div>
      </div>

      <Tabs active={tab} onChange={setTab} tabs={[
        { id: "overview", label: "Overview" }, { id: "modules", label: "Weekly modules" }, { id: "lectures", label: `Lectures (${allLectures.length})` }, { id: "readings", label: `Readings (${allReadings.length})` },
        { id: "assessments", label: `Assessments (${d.assessments.length})` }, { id: "resources", label: `Resources (${d.resources.length})` }, { id: "announcements", label: "Announcements" },
      ]} />

      {tab === "overview" && (
        <div className="grid grid-sidebar">
          <div className="stack">
            <Card title="Syllabus"><p style={{ whiteSpace: "pre-wrap" }}>{c.syllabus || "No syllabus recorded."}</p></Card>
            <Card title="Learning objectives">{(c.learning_objectives || []).length ? <ol>{c.learning_objectives.map((o: string, i: number) => <li key={i}>{o}</li>)}</ol> : <Empty title="No objectives recorded" />}</Card>
            <Card title="Assessment structure"><p>{c.assessment_structure || "Not recorded."}</p></Card>
          </div>
          <div className="stack">
            <Card title="Course information">
              <dl className="kv">
                <dt>Prerequisites</dt><dd>{c.prerequisites.length ? c.prerequisites.map((p: any) => `${p.code} (${p.kind})`).join(", ") : "None listed"}</dd>
                <dt>Lecture information</dt><dd>{c.lecture_information || "See offerings"}</dd>
                <dt>Lab requirements</dt><dd>{c.lab_requirements || "None recorded"}</dd>
                <dt>Source</dt><dd>{c.source_reference}</dd>
              </dl>
            </Card>
            <Card title="Offerings">
              {d.offerings.map((o: any) => (
                <div key={o.id} style={{ padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
                  <b className="mono small">{o.term} §{o.section}</b> <Badge tone="outline">{o.modality.replace("_", " ")}</Badge>
                  <div className="small">{o.instructor_name || "Self-study"}</div>
                  {o.meetings.map((m: any, i: number) => <div key={i} className="small mono">{m.kind} {DAYS[m.day_of_week]} {m.start_time.slice(0, 5)}–{m.end_time.slice(0, 5)} {m.location}</div>)}
                </div>
              ))}
            </Card>
          </div>
        </div>
      )}

      {tab === "modules" && (
        <div className="stack">
          {d.modules.length === 0 && <Card><Empty title="No modules yet">Course staff can add modules, lectures and activities in the Admin dashboard or through the API.</Empty></Card>}
          {d.modules.map((m: any) => (
            <Card key={m.id} title={`Week ${m.week_number} — ${m.title}`}>
              <p>{m.description}</p>
              {m.objectives?.length > 0 && <ul className="small">{m.objectives.map((o: string, i: number) => <li key={i}>{o}</li>)}</ul>}
              <h4 style={{ marginTop: 14 }}>Learning activities</h4>
              {m.activities.length === 0 && <span className="small">No activities in this module.</span>}
              {m.activities.map((a: any) => (
                <div key={a.id} className="row-between" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                  <div className="row" style={{ gap: 8 }}>
                    <input type="checkbox" checked={a.completed} onChange={() => toggleActivity(a)} aria-label={`Mark ${a.title} complete`} />
                    <Badge tone={a.kind === "lecture" ? "red" : a.kind === "assignment" ? "warning" : a.kind === "lab" ? "info" : "outline"}>{a.kind}</Badge>
                    <span style={{ fontSize: "var(--text-sm)", textDecoration: a.completed ? "line-through" : "none", opacity: a.completed ? 0.7 : 1 }}>{a.title}</span>
                  </div>
                  <span className="small mono">~{a.estimated_minutes} min</span>
                </div>
              ))}
            </Card>
          ))}
        </div>
      )}

      {tab === "lectures" && (
        <div className="stack">
          {allLectures.length === 0 && <Card><Empty title="No lectures yet" /></Card>}
          {allLectures.map((l: any) => (
            <Card key={l.id} title={l.title} actions={<Badge tone="outline">{l.source_label}</Badge>}>
              <p>{l.summary}</p>
              {l.transcript && <div className="card card-pad" style={{ background: "var(--surface-2)" }}><h4>Lecture notes</h4><p style={{ whiteSpace: "pre-wrap", marginBottom: 0 }}>{l.transcript}</p></div>}
              <div className="row" style={{ marginTop: 10 }}>
                {l.video_url && <a className="btn btn-sm" href={l.video_url} target="_blank" rel="noreferrer">Open video</a>}
                {l.notes_url && <a className="btn btn-sm" href={l.notes_url} target="_blank" rel="noreferrer">Open notes</a>}
              </div>
            </Card>
          ))}
        </div>
      )}

      {tab === "readings" && (
        <div className="stack">
          {allReadings.length === 0 && <Card><Empty title="No readings yet" /></Card>}
          {allReadings.map((r: any) => (
            <Card key={r.id} title={r.title} actions={<><Badge tone={r.required ? "red" : "outline"}>{r.required ? "Required" : "Optional"}</Badge><Badge tone="outline">{r.resource_type}</Badge></>}>
              <div className="small">Reference: {r.reference || "—"}</div>
              {r.url && <a className="btn btn-sm" style={{ marginTop: 8 }} href={r.url} target="_blank" rel="noreferrer">Open resource</a>}
            </Card>
          ))}
        </div>
      )}

      {tab === "assessments" && (
        <Card title="Assessments in this course" pad={false}>
          {d.assessments.length === 0 && <Empty title="No assessments published yet" />}
          {d.assessments.length > 0 && (
            <div className="table-wrap"><table className="data">
              <thead><tr><th>Assessment</th><th>Type</th><th>Due</th><th className="num">Points</th><th>Status</th><th></th></tr></thead>
              <tbody>{d.assessments.map((a: any) => (
                <tr key={a.id}>
                  <td><b>{a.title}</b></td><td>{a.is_exam ? <Badge tone="error">{a.kind}</Badge> : <Badge tone="outline">{a.kind}</Badge>}</td>
                  <td className="mono small">{a.due_at ? new Date(a.due_at).toLocaleString() : "—"}</td><td className="num">{a.max_points}</td>
                  <td>{a.submitted ? <Badge tone="success">Submitted</Badge> : <Badge tone="warning">Not submitted</Badge>}</td>
                  <td><Link className="btn btn-sm btn-primary" to={`/assignments/${a.id}`}>{a.is_exam ? "Open exam" : "Open"}</Link></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Card>
      )}

      {tab === "resources" && (
        <Card title="Course resources" pad={false}>
          {d.resources.length === 0 && <Empty title="No resources uploaded yet" />}
          {d.resources.map((r: any) => (
            <div key={r.id} className="row-between" style={{ padding: "10px 16px", borderBottom: "1px solid var(--border)" }}>
              <div><Badge tone="outline">{r.kind}</Badge> <b>{r.title}</b><div className="small">{new Date(r.created_at).toLocaleString()}</div></div>
              {r.file_url ? <button className="btn btn-sm" onClick={async () => { setErr(null); try { await downloadMedia(r.file_url, r.title); } catch (e: any) { setErr(e.message || "Download failed"); } }}>Download</button> : r.url ? <a className="btn btn-sm" href={r.url} target="_blank" rel="noreferrer">Open link</a> : null}
            </div>
          ))}
        </Card>
      )}

      {tab === "announcements" && (
        <div className="stack">
          {d.announcements.length === 0 && <Card><Empty title="No announcements" /></Card>}
          {d.announcements.map((a: any) => (
            <Card key={a.id} title={a.title} actions={<span className="small">{a.author_name} · {new Date(a.created_at).toLocaleDateString()}</span>}>
              <p style={{ whiteSpace: "pre-wrap", marginBottom: 0 }}>{a.body}</p>
            </Card>
          ))}
        </div>
      )}

      {resOpen && (
        <Modal title="Add course resource" onClose={() => setResOpen(false)} footer={<><button className="btn" onClick={() => setResOpen(false)}>Cancel</button><button className="btn btn-primary" disabled={busy || !resForm.title || (!resForm.url && !resForm.file)} onClick={uploadResource}>{busy ? "Uploading…" : "Add resource"}</button></>}>
          <Field label="Title"><input type="text" value={resForm.title} onChange={(e) => setResForm({ ...resForm, title: e.target.value })} /></Field>
          <div className="form-row">
            <Field label="Kind"><select value={resForm.kind} onChange={(e) => setResForm({ ...resForm, kind: e.target.value })}><option value="link">Link</option><option value="pdf">PDF</option><option value="document">Document</option><option value="image">Image</option><option value="video">Video</option><option value="code">Code / notebook</option></select></Field>
            <Field label="Link URL (for links)"><input type="text" value={resForm.url} onChange={(e) => setResForm({ ...resForm, url: e.target.value })} /></Field>
          </div>
          <Field label="Or upload a file" hint="Allowed: PDF, text, code, zip, images, video, notebooks (max 20 MB). Executable files are rejected.">
            <input type="file" onChange={(e) => setResForm({ ...resForm, file: e.target.files?.[0] || null })} />
          </Field>
        </Modal>
      )}

      {annOpen && (
        <Modal title="Post announcement" onClose={() => setAnnOpen(false)} footer={<><button className="btn" onClick={() => setAnnOpen(false)}>Cancel</button><button className="btn btn-primary" disabled={busy || !annForm.title || !annForm.body} onClick={postAnnouncement}>Post</button></>}>
          <Field label="Title"><input type="text" value={annForm.title} onChange={(e) => setAnnForm({ ...annForm, title: e.target.value })} /></Field>
          <Field label="Message"><textarea value={annForm.body} onChange={(e) => setAnnForm({ ...annForm, body: e.target.value })} /></Field>
        </Modal>
      )}
    </div>
  );
}
