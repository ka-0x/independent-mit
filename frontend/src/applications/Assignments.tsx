import { useMemoState, useWorkspaces } from "./Lectures";
import { useApi } from "../hooks/useApi";
import { Link } from "react-router-dom";
import { Badge, Card, Empty, ErrorBox, Loading, Notice, PageHeader } from "../components/ui";

export default function Assignments() {
  const courses = useApi<any>("/my-courses/");
  const list = courses.data?.courses || [];
  const courseIds = list.map((c: any) => c.course_id).join(",");
  const [workspaces, setWorkspaces] = useMemoState<any[]>([]);
  useWorkspaces(courseIds, setWorkspaces);

  const rows = workspaces.flatMap((w: any) => w.assessments.filter((a: any) => !a.is_exam).map((a: any) => ({ ...a, course_code: w.course.code, course_title: w.course.title, course_id: w.course.id })));
  rows.sort((a, b) => (a.due_at || "9999").localeCompare(b.due_at || "9999"));

  return (
    <div>
      <PageHeader eyebrow="Application 07 — Assessment & Grading" title="Assignments" lede="Problem sets, programming assignments, proofs, projects and written work for your enrolled courses." />
      <Notice tone="info"><strong>Independent assessment</strong>All grades are independent results. Automated and AI-assisted grades are labelled, can be reviewed, and are never official MIT grades.</Notice>
      <ErrorBox message={courses.error} onRetry={courses.reload} />
      {courses.loading && <Loading />}
      {!courses.loading && list.length === 0 && <Card><Empty title="No enrolled courses">Register in the <Link to="/catalog">Course Catalog</Link> first.</Empty></Card>}
      {!courses.loading && list.length > 0 && rows.length === 0 && !workspaces.length && <Loading label="Loading course assessments…" />}
      {list.length > 0 && rows.length === 0 && workspaces.length > 0 && <Card><Empty title="No assignments published">Course staff have not published assignments for your courses yet.</Empty></Card>}
      {rows.length > 0 && (
        <Card pad={false}>
          <div className="table-wrap"><table className="data">
            <thead><tr><th>Course</th><th>Assignment</th><th>Type</th><th>Due</th><th className="num">Points</th><th>Status</th><th></th></tr></thead>
            <tbody>{rows.map((a: any) => (
              <tr key={a.id}>
                <td className="mono"><Link to={`/courses/${a.course_id}`}>{a.course_code}</Link></td>
                <td><b>{a.title}</b></td>
                <td><Badge tone="outline">{a.kind.replace("_", " ")}</Badge></td>
                <td className="mono small">{a.due_at ? new Date(a.due_at).toLocaleString() : "No deadline"}</td>
                <td className="num">{a.max_points}</td>
                <td>{a.submitted ? <Badge tone="success">Submitted</Badge> : <Badge tone="warning">Not submitted</Badge>}</td>
                <td><Link className="btn btn-sm btn-primary" to={`/assignments/${a.id}`}>Open</Link></td>
              </tr>
            ))}</tbody>
          </table></div>
        </Card>
      )}
    </div>
  );
}
