import { useMemoState, useWorkspaces } from "./Lectures";
import { useApi } from "../hooks/useApi";
import { Link } from "react-router-dom";
import { Badge, Card, Empty, ErrorBox, Loading, PageHeader } from "../components/ui";

export default function Readings() {
  const courses = useApi<any>("/my-courses/");
  const list = courses.data?.courses || [];
  const courseIds = list.map((c: any) => c.course_id).join(",");
  const [data, setData] = useMemoState<any[]>([]);
  useWorkspaces(courseIds, setData);

  return (
    <div>
      <PageHeader eyebrow="Learning" title="Readings" lede="Required and optional readings from your enrolled courses. Reference labels say where each item comes from." />
      <ErrorBox message={courses.error} onRetry={courses.reload} />
      {courses.loading && <Loading />}
      {!courses.loading && list.length === 0 && <Card><Empty title="No enrolled courses">Register in the <Link to="/catalog">Course Catalog</Link> to see readings.</Empty></Card>}
      {data.map((w: any) => {
        const readings = [...w.modules.flatMap((m: any) => m.readings), ...(w.unassigned_readings || [])];
        return (
          <div key={w.course.id} style={{ marginBottom: 20 }}>
            <div className="divider-label"><span className="course-code">{w.course.code}</span> {w.course.title} — <Link to={`/courses/${w.course.id}`}>open workspace</Link></div>
            {readings.length === 0 ? <Card><span className="small">No readings recorded for this course yet.</span></Card> : (
              <Card pad={false}>
                <div className="table-wrap"><table className="data">
                  <thead><tr><th>Reading</th><th>Type</th><th>Reference</th><th>Status</th><th></th></tr></thead>
                  <tbody>{readings.map((r: any) => (
                    <tr key={r.id}><td><b>{r.title}</b></td><td><Badge tone="outline">{r.resource_type}</Badge></td><td className="small">{r.reference || "—"}</td><td>{r.required ? <Badge tone="red">Required</Badge> : <Badge tone="outline">Optional</Badge>}</td><td>{r.url ? <a className="btn btn-sm" href={r.url} target="_blank" rel="noreferrer">Open</a> : null}</td></tr>
                  ))}</tbody>
                </table></div>
              </Card>
            )}
          </div>
        );
      })}
    </div>
  );
}
