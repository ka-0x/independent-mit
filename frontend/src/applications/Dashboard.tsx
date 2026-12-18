import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { Card, Empty, Loading, ProgressBar, Stat, Badge, ErrorBox } from "../components/ui";

const APPS = [
  { no: "01", name: "Class Planner", to: "/class-planner", desc: "Weekly timetable, conflicts and conflict-free schedules." },
  { no: "02", name: "Degree Audit", to: "/degree-audit", desc: "Requirement engine, units and prerequisite checks." },
  { no: "03", name: "Academic Planner", to: "/planner", desc: "Multi-semester plan with prerequisite validation." },
  { no: "04", name: "Course Catalog", to: "/catalog", desc: "Authoritative subject database with source labels." },
  { no: "05", name: "Academic Calendar", to: "/calendar", desc: "Terms, classes, deadlines, exams, ICS sync." },
  { no: "06", name: "Learning (LMS)", to: "/courses", desc: "Course workspaces, lectures, readings, activities." },
  { no: "07", name: "Assessment & Grading", to: "/assignments", desc: "Submissions, rubrics, automated and AI-assisted grading." },
  { no: "08", name: "AI Faculty", to: "/ai-faculty", desc: "Professor, TA, Grader, Lab Instructor, Advisor, Exam Officer." },
  { no: "09", name: "Laboratory", to: "/laboratory", desc: "Sandboxed Python, C, C++ and simulation labs." },
  { no: "10", name: "Academic Records", to: "/transcript", desc: "Transcript, semester reports, mastery evidence." },
  { no: "11", name: "Discussions & Office Hours", to: "/discussions", desc: "Course boards, accepted answers, appointments." },
  { no: "12", name: "Course Intelligence", to: "/analytics", desc: "Mastery, workload, weaknesses and recommendations." },
];

export default function Dashboard() {
  const { user, profile, isAdmin } = useAuth();
  const audit = useApi<any>("/degree-audit/");
  const analytics = useApi<any>("/analytics/");
  const courses = useApi<any>("/my-courses/");
  const events = useApi<any>("/calendar/events/");

  const nextEvents = (events.data?.events || [])
    .filter((e: any) => e.starts_at && new Date(e.starts_at) >= new Date())
    .slice(0, 6);
  const enrolled = courses.data?.courses || [];
  const recs = analytics.data?.recommendations || [];

  return (
    <div>
      <div className="campus-hero">
        <div className="eyebrow">Independent MIT · Digital Campus</div>
        <h1>Welcome, {user?.display_name || user?.username}.</h1>
        <p>
          {profile?.programme ? `${profile.student_number} · ${audit.data?.programme?.name || "Loading programme…"}. ` : "Select your programme in Settings. "}
          <span className="motto">Mens et Manus — learn the theory, then build and test it.</span>
        </p>
        <div className="row">
          <Link className="btn btn-primary" to="/courses">Go to my courses</Link>
          <Link className="btn" style={{ background: "rgba(255,255,255,0.08)", color: "#fff", borderColor: "rgba(255,255,255,0.25)" }} to="/ai-faculty">Ask the AI Faculty</Link>
          {isAdmin && <Link className="btn" style={{ background: "rgba(255,255,255,0.08)", color: "#fff", borderColor: "rgba(255,255,255,0.25)" }} to="/admin">Admin dashboard</Link>}
        </div>
      </div>

      <ErrorBox message={audit.error || analytics.error} onRetry={() => { audit.reload(); analytics.reload(); }} />

      <div className="grid grid-4" style={{ marginBottom: 20 }}>
        <Stat label="Programme progress" value={audit.data ? `${audit.data.summary.progress_percent ?? 0}%` : "…"} sub={audit.data ? `${audit.data.summary.requirements_satisfied}/${audit.data.summary.requirements_total} requirements` : ""} />
        <Stat label="Completed units" value={audit.data ? audit.data.summary.completed_units : "…"} sub={audit.data ? `${audit.data.summary.remaining_units} units remaining (required)` : ""} plain />
        <Stat label="Assessment average" value={(() => { const v = (analytics.data?.courses || []).map((c: any) => c.assessment_average).filter((x: any) => x != null); return v.length ? `${Math.round(v.reduce((a: number, b: number) => a + b, 0) / v.length)}%` : "—"; })()} sub="From graded assessments only" />
        <Stat label="Study time recorded" value={analytics.data ? `${Math.round((analytics.data.study?.total_minutes || 0) / 60)}h` : "…"} sub={`${analytics.data?.weak_topics?.length || 0} weak topic(s) detected`} plain />
      </div>

      <div className="grid grid-sidebar">
        <div>
          <Card title="Campus applications">
            <div className="app-launch">
              {APPS.map((a) => (
                <Link key={a.no} to={a.to} className="app-tile">
                  <span className="tile-no">APP {a.no}</span>
                  <b>{a.name}</b>
                  <span>{a.desc}</span>
                </Link>
              ))}
            </div>
          </Card>

          <Card title="My courses" actions={<Link className="btn btn-sm" to="/courses">Open My Courses</Link>}>
            {courses.loading && <Loading />}
            {!courses.loading && enrolled.length === 0 && <Empty title="No enrolments yet">Browse the <Link to="/catalog">Course Catalog</Link> and register for a subject.</Empty>}
            {enrolled.map((c: any) => (
              <div key={c.enrolment_id} style={{ padding: "12px 0", borderBottom: "1px solid var(--border)" }}>
                <div className="row-between">
                  <div>
                    <span className="course-code">{c.code}</span> <Badge tone="outline">{c.term}</Badge> {c.status === "completed" && <Badge tone="success">Completed</Badge>}
                    <h3 style={{ marginTop: 2 }}><Link to={`/courses/${c.course_id}`}>{c.title}</Link></h3>
                  </div>
                  <span className="mono small">{c.progress.completed}/{c.progress.total} activities</span>
                </div>
                <ProgressBar value={c.progress.percent} tone="info" />
              </div>
            ))}
          </Card>
        </div>

        <div className="stack">
          <Card title="Upcoming" actions={<Link className="btn btn-sm" to="/calendar">Calendar</Link>}>
            {events.loading && <Loading />}
            {!events.loading && nextEvents.length === 0 && <Empty title="Nothing scheduled">Deadlines and classes appear here once you enrol.</Empty>}
            {nextEvents.map((e: any) => (
              <div key={e.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                <div className="row" style={{ gap: 6 }}>
                  <Badge tone={e.kind === "deadline" || e.kind === "exam" ? "error" : e.kind === "lecture" ? "red" : "info"}>{e.kind.replace("_", " ")}</Badge>
                  <span className="small mono">{new Date(e.starts_at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}</span>
                </div>
                <div style={{ fontSize: "var(--text-sm)", marginTop: 3 }}>{e.title}</div>
              </div>
            ))}
          </Card>

          <Card title="Advisor recommendations" actions={<Link className="btn btn-sm" to="/analytics">Analytics</Link>}>
            {analytics.loading && <Loading />}
            {!analytics.loading && recs.slice(0, 4).map((r: any, i: number) => (
              <div key={i} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                <div className="row" style={{ gap: 6 }}><Badge tone={r.priority === "high" ? "error" : r.priority === "medium" ? "warning" : "info"}>{r.priority}</Badge><b style={{ fontSize: "var(--text-sm)" }}>{r.title}</b></div>
                <div className="small" style={{ marginTop: 3 }}>{r.detail}</div>
              </div>
            ))}
          </Card>
        </div>
      </div>
    </div>
  );
}
