import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Modal, Notice, PageHeader, Tabs } from "../components/ui";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default function CourseDetail() {
  const { id } = useParams();
  const course = useApi<any>(`/courses/${id}/`);
  const versions = useApi<any>(`/courses/${id}/versions/`);
  const terms = useApi<any>("/terms/");
  const myCourses = useApi<any>("/my-courses/");
  const [tab, setTab] = useState("overview");
  const [enrolOpen, setEnrolOpen] = useState(false);
  const [offeringId, setOfferingId] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const c = course.data;
  const currentTerm = results(terms.data).find((t: any) => t.is_current);
  const termCode = (tid: number) => results(terms.data).find((t: any) => t.id === tid)?.code || "";
  const isEnrolled = (myCourses.data?.courses || []).some((x: any) => x.course_id === c?.id);

  const enrol = async () => {
    if (!offeringId) { setErr("Choose an offering (section) first."); return; }
    setBusy(true); setErr(null);
    try {
      await api.post("/enrolments/", { offering: Number(offeringId) });
      setMsg("You are registered. The course is now in My Courses and its meetings appear in your calendar.");
      setEnrolOpen(false);
      myCourses.reload();
      course.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  if (course.loading) return <Loading label="Loading course…" />;
  if (course.error || !c) return <ErrorBox message={course.error || "Course not found"} onRetry={course.reload} />;

  const upcoming = (c.offerings || []).filter((o: any) => !currentTerm || o.term_code === currentTerm.code || Number(o.term) === Number(currentTerm.id));

  return (
    <div>
      <PageHeader
        eyebrow={`${c.code} · ${c.department_name}`}
        title={c.title}
        lede={c.description}
        actions={<>
          <Link className="btn" to="/catalog">← Catalog</Link>
          {isEnrolled ? <Link className="btn btn-primary" to={`/courses/${c.id}`}>Open course workspace</Link> : <button className="btn btn-primary" onClick={() => { setEnrolOpen(true); setErr(null); setMsg(null); }}>Register for this course</button>}
        </>}
      />
      {msg && <Notice tone="success">{msg}</Notice>}
      <div className="row" style={{ marginBottom: 16 }}>
        <Badge tone="mono">{c.units} units</Badge>
        {c.is_verified ? <Badge tone="success">Verified</Badge> : <Badge tone="warning">UNVERIFIED — REQUIRES ACADEMIC REVIEW</Badge>}
        <Badge tone="outline">{c.content_origin === "independent" ? "Independent MIT content" : "Unverified placeholder content"}</Badge>
        <Badge tone="outline">Licence: {c.licence}</Badge>
      </div>
      <Notice tone="warning"><strong>Source reference</strong>{c.source_reference}</Notice>

      <Tabs active={tab} onChange={setTab} tabs={[{ id: "overview", label: "Overview" }, { id: "syllabus", label: "Syllabus & objectives" }, { id: "offerings", label: "Offerings & meetings" }, { id: "versions", label: "Version history" }]} />

      {tab === "overview" && (
        <div className="grid grid-sidebar">
          <div className="stack">
            <Card title="Description"><p>{c.description}</p></Card>
            <Card title="Prerequisites and corequisites">
              {c.prerequisite_text && <p className="small" style={{ marginBottom: 8 }}>Source text: {c.prerequisite_text}</p>}
              {c.prerequisites.length === 0 ? <Empty title="No prerequisites listed" /> : (
                <table className="data"><thead><tr><th>Course</th><th>Title</th><th>Type</th></tr></thead>
                  <tbody>{c.prerequisites.map((p: any) => (
                    <tr key={p.id}><td className="mono"><Link to={`/catalog/${p.id ?? ""}`}>{p.code}</Link></td><td>{p.title}</td><td><Badge tone="outline">{p.kind}</Badge></td></tr>
                  ))}</tbody>
                </table>
              )}
            </Card>
            <Card title="Assessment structure"><p>{c.assessment_structure || "Not recorded."}</p></Card>
            <Card title="Laboratory requirements"><p>{c.lab_requirements || "No laboratory requirement recorded."}</p></Card>
          </div>
          <div className="stack">
            <Card title="Course facts">
              <dl className="kv">
                <dt>Course number</dt><dd className="mono">{c.code}</dd>
                <dt>Department</dt><dd>{c.department_name}</dd>
                <dt>Units</dt><dd>{c.units}</dd>
                <dt>Difficulty</dt><dd>{c.difficulty || "Not verified"}</dd>
                <dt>Lecture info</dt><dd>{c.lecture_information || "See offerings"}</dd>
              </dl>
            </Card>
            <Card title="Required readings">
              {(c.required_readings || []).length === 0 ? <span className="small">None recorded.</span> : <ul>{c.required_readings.map((r: any, i: number) => <li key={i}>{typeof r === "string" ? r : r.title}</li>)}</ul>}
            </Card>
          </div>
        </div>
      )}

      {tab === "syllabus" && (
        <div className="grid grid-2">
          <Card title="Learning objectives">
            {(c.learning_objectives || []).length === 0 ? <Empty title="No objectives recorded" /> : <ol>{c.learning_objectives.map((o: string, i: number) => <li key={i} style={{ marginBottom: 6 }}>{o}</li>)}</ol>}
          </Card>
          <Card title="Syllabus"><p style={{ whiteSpace: "pre-wrap" }}>{c.syllabus || "Not recorded."}</p></Card>
        </div>
      )}

      {tab === "offerings" && (
        <div className="stack">
          {upcoming.length === 0 && <Card><Empty title="No offerings in the current term">Choose another term or ask the administrator to add an offering.</Empty></Card>}
          {upcoming.map((o: any) => (
            <Card key={o.id} title={`Section ${o.section} — ${o.term_code}`} actions={<Badge tone="outline">{o.modality.replace("_", " ")}</Badge>}>
              <p className="small">Instructor: {o.instructor_name || "—"} · Capacity {o.capacity} {o.notes && `· ${o.notes}`}</p>
              {o.meetings.length === 0 ? <Empty title="Asynchronous offering">No fixed meeting times. Define personal study sessions in the Class Planner.</Empty> : (
                <div className="scroll-x">
                  <table className="data">
                    <thead><tr><th>Type</th><th>Day</th><th>Time</th><th>Location</th><th>Notes</th></tr></thead>
                    <tbody>{o.meetings.map((m: any) => (
                      <tr key={m.id}><td><Badge tone={m.kind === "lecture" ? "red" : m.kind === "lab" ? "info" : "outline"}>{m.kind_label}</Badge></td><td>{DAYS[m.day_of_week]}</td><td className="mono">{m.start_time.slice(0, 5)}–{m.end_time.slice(0, 5)}</td><td>{m.location || "Online"}</td><td>{m.notes}</td></tr>
                    ))}</tbody>
                  </table>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {tab === "versions" && (
        <Card title="Historical versions">
          {(versions.data || []).length === 0 ? <Empty title="No historical versions" /> : (
            <table className="data">
              <thead><tr><th>Recorded</th><th>Change note</th><th>Snapshot</th></tr></thead>
              <tbody>{(versions.data || []).map((v: any) => (
                <tr key={v.id}><td className="mono small">{new Date(v.created_at).toLocaleString()}</td><td>{v.change_note}</td><td><details><summary className="small">View snapshot</summary><pre style={{ marginTop: 8 }}>{JSON.stringify(v.snapshot, null, 2)}</pre></details></td></tr>
              ))}</tbody>
            </table>
          )}
        </Card>
      )}

      {enrolOpen && (
        <Modal title={`Register: ${c.code} ${c.title}`} onClose={() => setEnrolOpen(false)} footer={<><button className="btn" onClick={() => setEnrolOpen(false)}>Cancel</button><button className="btn btn-primary" disabled={busy} onClick={enrol}>{busy ? "Registering…" : "Register"}</button></>}>
          <ErrorBox message={err} />
          <Field label="Offering (term and section)">
            <select value={offeringId} onChange={(e) => setOfferingId(e.target.value)}>
              <option value="">Choose an offering…</option>
              {(c.offerings || []).map((o: any) => (
                <option key={o.id} value={o.id}>{o.term_code} · Section {o.section} · {o.modality.replace("_", " ")}{o.meetings?.[0] ? ` · first meeting ${DAYS[o.meetings[0].day_of_week]} ${o.meetings[0].start_time.slice(0, 5)}` : " · asynchronous"}</option>
              ))}
            </select>
          </Field>
          <p className="small">Registration creates a course workspace, adds class meetings to your calendar, and makes course assessments available. Prerequisite order is checked by the Academic Planner and Degree Audit.</p>
        </Modal>
      )}
    </div>
  );
}
