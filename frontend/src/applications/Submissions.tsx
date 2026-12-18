import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Loading, PageHeader } from "../components/ui";

export default function Submissions() {
  const subs = useApi<any>("/submissions/");
  const list = results(subs.data);
  return (
    <div>
      <PageHeader eyebrow="Assessment" title="Submissions" lede="Every attempt you have submitted, with timestamps, automated test results and grading status. Previous attempts and grades are always preserved." />
      <ErrorBox message={subs.error} onRetry={subs.reload} />
      {subs.loading && <Loading />}
      {!subs.loading && list.length === 0 && <Card><Empty title="No submissions yet">Open an assignment in <Link to="/assignments">Assignments</Link> to submit your first attempt.</Empty></Card>}
      {list.length > 0 && (
        <Card pad={false}>
          <div className="table-wrap"><table className="data">
            <thead><tr><th>Submitted</th><th>Course</th><th>Assessment</th><th className="num">Attempt</th><th>Tests</th><th>Status</th><th>Grade</th><th></th></tr></thead>
            <tbody>{list.map((s: any) => (
              <tr key={s.id}>
                <td className="mono small">{new Date(s.submitted_at).toLocaleString()}{s.is_late && <div><Badge tone="error">late</Badge></div>}</td>
                <td className="mono">{s.course_code}</td>
                <td><Link to={`/assignments/${s.assessment}`}>{s.assessment_title}</Link></td>
                <td className="num">{s.attempt_number}</td>
                <td>{s.tests_total ? `${s.tests_passed}/${s.tests_total}` : "—"}</td>
                <td><Badge tone={s.status === "finalized" ? "success" : s.status === "graded" ? "pending" : "outline"}>{s.status.replace("_", " ")}</Badge></td>
                <td className="mono">{s.grade ? `${Number(s.grade.percentage).toFixed(1)}% (${s.grade.letter})` : "—"}</td>
                <td>{s.grade && <Link className="btn btn-sm" to={`/grades/${s.id}`}>Report</Link>}</td>
              </tr>
            ))}</tbody>
          </table></div>
        </Card>
      )}
    </div>
  );
}
