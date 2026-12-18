import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { Badge, Card, Empty, ErrorBox, Loading, PageHeader } from "../components/ui";

/** Aggregate lectures across every enrolled course workspace. */
export function useEnrolledWorkspaces() {
  const courses = useApi<any>("/my-courses/");
  return courses;
}

export default function Lectures() {
  const courses = useApi<any>("/my-courses/");
  const list = courses.data?.courses || [];
  const courseIds = list.map((c: any) => c.course_id).join(",");
  // Fetch workspaces for each course (small number, parallel).
  const workspaces = useApi<any[]>(courseIds ? "__parallel__" : null, [courseIds]);
  const [data, setData] = useMemoState<any[]>([]);
  useWorkspaces(courseIds, setData, workspaces.reload);

  return (
    <div>
      <PageHeader eyebrow="Learning" title="Lectures" lede="All lecture material from your enrolled courses: summaries, lecture notes, and media links." />
      <ErrorBox message={courses.error} onRetry={courses.reload} />
      {courses.loading && <Loading />}
      {!courses.loading && list.length === 0 && <Card><Empty title="No enrolled courses">Register in the <Link to="/catalog">Course Catalog</Link> to see lectures.</Empty></Card>}
      {data.map((w: any) => (
        <div key={w.course.id} style={{ marginBottom: 20 }}>
          <div className="divider-label"><span className="course-code">{w.course.code}</span> {w.course.title} — <Link to={`/courses/${w.course.id}`}>open workspace</Link></div>
          {(() => {
            const lectures = [...w.modules.flatMap((m: any) => m.lectures), ...(w.unassigned_lectures || [])];
            if (!lectures.length) return <Card><span className="small">No lectures published in this course yet.</span></Card>;
            return lectures.map((l: any) => (
              <Card key={l.id} title={l.title} actions={<Badge tone="outline">{l.source_label}</Badge>}>
                <p>{l.summary}</p>
                {l.transcript && <p style={{ whiteSpace: "pre-wrap", marginBottom: 8 }}>{l.transcript}</p>}
                <div className="row">
                  {l.video_url && <a className="btn btn-sm" href={l.video_url} target="_blank" rel="noreferrer">Video</a>}
                  {l.notes_url && <a className="btn btn-sm" href={l.notes_url} target="_blank" rel="noreferrer">Notes</a>}
                  <Link className="btn btn-sm" to={`/ai-faculty?course=${w.course.id}`}>Ask the Professor about this course</Link>
                </div>
              </Card>
            ));
          })()}
        </div>
      ))}
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "../services/api";

export function useMemoState<T>(initial: T) {
  return useState<T>(initial);
}

export function useWorkspaces(courseIds: string, setData: (v: any[]) => void, _dep?: any) {
  useEffect(() => {
    let cancelled = false;
    if (!courseIds) { setData([]); return; }
    (async () => {
      const ids = courseIds.split(",").filter(Boolean);
      const results = await Promise.all(ids.map((id) => api.get(`/courses/${id}/workspace/`).catch(() => null)));
      if (!cancelled) setData(results.filter(Boolean));
    })();
    return () => { cancelled = true; };
  }, [courseIds]);
}
