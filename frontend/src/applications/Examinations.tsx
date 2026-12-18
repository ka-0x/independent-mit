import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useMemoState, useWorkspaces } from "./Lectures";
import { Badge, Card, Empty, ErrorBox, Loading, PageHeader } from "../components/ui";

export default function Examinations() {
  const courses = useApi<any>("/my-courses/");
  const list = courses.data?.courses || [];
  const courseIds = list.map((c: any) => c.course_id).join(",");
  const [workspaces, setWorkspaces] = useMemoState<any[]>([]);
  useWorkspaces(courseIds, setWorkspaces);
  const exams = workspaces.flatMap((w: any) => w.assessments.filter((a: any) => a.is_exam).map((a: any) => ({ ...a, course_code: w.course.code, course_id: w.course.id })));

  return (
    <div>
      <PageHeader eyebrow="Application 07 & 08 — Examination Officer" title="Examinations" lede="Timed assessments for your enrolled courses. Start a session to begin the clock. Every attempt is recorded and marked through the grading workflow." />
      <ErrorBox message={courses.error} onRetry={courses.reload} />
      {courses.loading && <Loading />}
      {!courses.loading && exams.length === 0 && <Card><Empty title="No examinations scheduled">Quiz, midterm, final and practical examinations appear here when they are published for your courses.</Empty></Card>}
      {exams.map((e: any) => (
        <Card key={e.id} title={e.title} actions={<><Badge tone="error">{e.kind}</Badge><Badge tone="outline">{e.course_code}</Badge></>}>
          <div className="row-between">
            <div>
              <div className="small">Timed examination · {e.max_points} points · {e.submitted ? "Submitted" : "Not submitted"}</div>
              <div className="small">Rules: individual attempt, closed workspace, one submission, timer enforced by the Examination Officer workflow. Independent practice examination — not an official MIT examination.</div>
            </div>
            <Link className="btn btn-primary" to={`/assignments/${e.id}`}>{e.submitted ? "View details" : "Open examination"}</Link>
          </div>
        </Card>
      ))}
    </div>
  );
}
