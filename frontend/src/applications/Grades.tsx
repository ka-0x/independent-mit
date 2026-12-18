import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Loading, Notice, PageHeader, Stat } from "../components/ui";

export default function Grades() {
  const { isStaff } = useAuth();
  const subs = useApi<any>("/submissions/");
  const reviews = useApi<any>("/grade-reviews/");
  const list = results(subs.data).filter((s: any) => s.grade);
  const pending = results(reviews.data).filter((r: any) => r.status === "open");

  const finalized = list.filter((s: any) => s.grade.is_finalized);
  const avg = finalized.length ? finalized.reduce((a: number, s: any) => a + Number(s.grade.percentage), 0) / finalized.length : null;

  return (
    <div>
      <PageHeader
        eyebrow="Application 07 — Assessment & Grading"
        title={isStaff ? "Gradebook" : "Grades"}
        lede={isStaff ? "All student submissions, including grades awaiting finalization and open reviews. Finalized grades change only through a recorded revision." : "Every graded attempt with origin labels. AI-assisted grades await finalization; finalized grades change only through a grade review, and every change is kept in the audit history."}
      />
      <Notice tone="warning"><strong>Independent results</strong>These are Independent MIT assessment results. They are not official MIT grades and cannot be converted into an MIT transcript.</Notice>
      <ErrorBox message={subs.error} onRetry={subs.reload} />

      <div className="grid grid-3" style={{ marginBottom: 18 }}>
        <Stat label={isStaff ? "Graded submissions" : "Graded attempts"} value={list.length} sub={`${finalized.length} finalized`} />
        <Stat label={isStaff ? "Open grade reviews" : "Average of finalized grades"} value={isStaff ? pending.length : avg != null ? `${avg.toFixed(1)}%` : "—"} sub={isStaff ? "Resolve reviews in the grading report" : "Weighted equally across final attempts"} plain />
        <Stat label="Awaiting finalization" value={list.filter((s: any) => !s.grade.is_finalized).length} sub="AI-assisted grades need review before they are final" />
      </div>

      {subs.loading && <Loading />}
      {!subs.loading && list.length === 0 && <Card><Empty title="No grades yet">Grades appear after you submit an assessment and it is graded.</Empty></Card>}
      {list.length > 0 && (
        <Card pad={false}>
          <div className="table-wrap"><table className="data">
            <thead><tr>{isStaff && <th>Student</th>}<th>Course</th><th>Assessment</th><th className="num">Attempt</th><th className="num">Score</th><th>Grade</th><th>Origin</th><th>Status</th><th></th></tr></thead>
            <tbody>{list.map((s: any) => (
              <tr key={s.id}>
                {isStaff && <td>{s.student_name}</td>}
                <td className="mono">{s.course_code}</td>
                <td>{s.assessment_title}<div className="small mono">{new Date(s.submitted_at).toLocaleDateString()}</div></td>
                <td className="num">{s.attempt_number}</td>
                <td className="num mono">{Number(s.grade.score).toFixed(1)}/{Number(s.grade.max_points)}</td>
                <td><b className="mono">{Number(s.grade.percentage).toFixed(1)}%</b> ({s.grade.letter})</td>
                <td>{s.grade.is_ai_assisted ? <Badge tone="pending">AI-assisted</Badge> : <Badge tone="outline">Manual</Badge>}</td>
                <td>{s.grade.is_finalized ? <Badge tone="success">Finalized</Badge> : <Badge tone="warning">Awaiting finalization</Badge>}</td>
                <td><Link className="btn btn-sm btn-primary" to={`/grades/${s.id}`}>{isStaff ? "Grade / report" : "Report"}</Link></td>
              </tr>
            ))}</tbody>
          </table></div>
        </Card>
      )}

      {isStaff && pending.length > 0 && (
        <Card title="Open grade reviews" pad={false}>
          {pending.map((r: any) => (
            <div key={r.id} className="row-between" style={{ padding: "10px 16px", borderBottom: "1px solid var(--border)" }}>
              <div><b>{r.student_name}</b> · {r.course_code} — {r.assessment_title}<div className="small">“{r.reason}”</div></div>
              <Link className="btn btn-sm" to={`/grades/${r.submission}`}>Open submission</Link>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
