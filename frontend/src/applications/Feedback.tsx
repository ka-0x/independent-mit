import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Loading, Markdown, PageHeader } from "../components/ui";

export default function Feedback() {
  const grades = useApi<any>("/my-grades/");
  const list = results(grades.data).filter((g: any) => g.grade?.feedback?.length);

  return (
    <div>
      <PageHeader eyebrow="Assessment" title="Feedback" lede="All feedback on your graded work, newest first. AI-generated feedback is labelled; use the grading report to request a review." />
      <ErrorBox message={grades.error} onRetry={grades.reload} />
      {grades.loading && <Loading />}
      {!grades.loading && list.length === 0 && <Card><Empty title="No feedback yet">Feedback appears here after your submissions are graded.</Empty></Card>}
      {list.map((s: any) => (
        <Card key={s.id} title={`${s.course_code} — ${s.assessment_title} · attempt ${s.attempt_number}`} actions={<><Badge tone="info">{Number(s.grade.percentage).toFixed(1)}%</Badge><Link className="btn btn-sm" to={`/grades/${s.id}`}>Grading report</Link></>}>
          {s.grade.feedback.map((f: any) => (
            <div key={f.id} style={{ marginBottom: 12 }}>
              <div className="small" style={{ marginBottom: 4 }}>{f.author_name} · {new Date(f.created_at).toLocaleString()} {f.is_ai_generated && <Badge tone="pending">AI-generated</Badge>}</div>
              <Markdown text={f.body} />
            </div>
          ))}
        </Card>
      ))}
    </div>
  );
}
