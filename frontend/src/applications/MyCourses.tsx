import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Loading, Notice, PageHeader, ProgressBar } from "../components/ui";

export default function MyCourses() {
  const courses = useApi<any>("/my-courses/");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const list = courses.data?.courses || [];

  const complete = async (c: any) => {
    if (!window.confirm(`Mark ${c.code} complete? An academic record is created from your finalized grades (or as a supplementary mastery record if no assessed work exists).`)) return;
    setErr(null); setMsg(null);
    try {
      const res = await api.post(`/enrolments/${c.enrolment_id}/complete/`);
      setMsg(`${c.code} completed. Record type: ${res.record.record_type}${res.record.score != null ? `, score ${res.record.score}%` : ""}. See the transcript.`);
      courses.reload();
    } catch (e: any) { setErr(e.message); }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Application 06 — Learning"
        title="My Courses"
        lede="Every registered course has its own workspace with modules, lectures, readings, activities, resources and assessments."
        actions={<Link className="btn btn-primary" to="/catalog">Register for a course</Link>}
      />
      <ErrorBox message={err || courses.error} onRetry={courses.reload} />
      {msg && <Notice tone="success">{msg}</Notice>}
      {courses.loading && <Loading />}
      {!courses.loading && list.length === 0 && (
        <Card><Empty title="You are not registered in any course yet">Open the <Link to="/catalog">Course Catalog</Link>, choose a course and select "Register for this course".</Empty></Card>
      )}
      <div className="grid grid-2">
        {list.map((c: any) => (
          <Card key={c.enrolment_id} className="" title={<span><span className="course-code">{c.code}</span> — {c.title}</span>} actions={<Badge tone={c.status === "completed" ? "success" : "info"}>{c.status}</Badge>}>
            <p className="small">{c.description}</p>
            <div className="row small" style={{ marginBottom: 8 }}>
              <Badge tone="outline">{c.term}</Badge><Badge tone="outline">Section {c.section}</Badge><Badge tone="outline">{c.units} units</Badge><Badge tone="outline">{c.instructor_name || "Independent study"}</Badge>
            </div>
            <div className="row-between small" style={{ marginBottom: 4 }}><span>Learning activities completed</span><span className="mono">{c.progress.completed}/{c.progress.total} ({c.progress.percent}%)</span></div>
            <ProgressBar value={c.progress.percent} tone="info" />
            <div className="row" style={{ marginTop: 14 }}>
              <Link className="btn btn-primary btn-sm" to={`/courses/${c.course_id}`}>Open workspace</Link>
              {c.status !== "completed" && <button className="btn btn-sm" onClick={() => complete(c)}>Mark course complete</button>}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
