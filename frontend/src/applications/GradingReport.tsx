import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Markdown, Notice, PageHeader, Stat } from "../components/ui";

export default function GradingReport() {
  const { id } = useParams();
  const { isStaff, user } = useAuth();
  const sub = useApi<any>(`/submissions/${id}/`, [id]);
  const revisions = useApi<any>(`/submissions/${id}/revisions/`, [id]);
  const reviewsAll = useApi<any>("/grade-reviews/");
  const [assessment, setAssessment] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [mode, setMode] = useState("auto");
  const [scores, setScores] = useState<Record<string, { points: string; comment: string }>>({});
  const [feedback, setFeedback] = useState("");
  const [reviewReason, setReviewReason] = useState("");
  const [resolution, setResolution] = useState("");

  const s = sub.data;
  useEffect(() => {
    if (s?.assessment) {
      api.get(`/assessments/${s.assessment}/`).then((a) => {
        setAssessment(a);
        const init: Record<string, { points: string; comment: string }> = {};
        (a.rubric_detail?.criteria || []).forEach((c: any) => { init[c.id] = { points: "", comment: "" }; });
        setScores(init);
      }).catch(() => null);
      if (isStaff) setMode(s.grade?.is_finalized ? "auto" : "auto");
    }
  }, [s?.assessment]);

  if (sub.loading && !s) return <Loading label="Loading grading report…" />;
  if (sub.error || !s) return <ErrorBox message={sub.error || "Submission not found"} onRetry={sub.reload} />;

  const g = s.grade;
  const criteria = assessment?.rubric_detail?.criteria || [];
  const myReviews = results(reviewsAll.data).filter((r: any) => r.submission === s.id && (isStaff || r.student === user?.id));

  const runAction = async (fn: () => Promise<any>, ok: string) => {
    setBusy(true); setErr(null); setMsg(null);
    try { await fn(); setMsg(ok); sub.reload(); revisions.reload(); reviewsAll.reload(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const gradeNow = (finalize: boolean) => runAction(async () => {
    const payload: any = { mode, feedback, finalize };
    if (mode === "manual") {
      payload.manual_scores = criteria.map((c: any) => ({ criterion_id: c.id, points: Number(scores[c.id]?.points || 0), comment: scores[c.id]?.comment || "" }));
      if (!payload.manual_scores.length) throw new Error("This assessment has no rubric criteria. Add a rubric first.");
    }
    await api.post(`/submissions/${s.id}/grade/`, payload);
  }, finalize ? "Grading saved and grade finalized." : "Grading saved. Finalize it to lock the grade.");

  const finalize = () => window.confirm("Finalize this grade? Finalized grades cannot be changed without a grade review.") && runAction(() => api.post(`/submissions/${s.id}/finalize/`), "Grade finalized.");

  const requestReview = () => runAction(() => api.post(`/submissions/${s.id}/review/`, { reason: reviewReason }), "Review requested. A grader will respond.");

  const resolveReview = (review: any, decision: "accept" | "reject") => {
    const payload: any = { decision, resolution: resolution || (decision === "accept" ? "Grade revised after review." : "No change to the grade.") };
    if (decision === "accept") {
      if (mode === "manual" && criteria.length) {
        payload.manual_scores = criteria.map((c: any) => ({ criterion_id: c.id, points: Number(scores[c.id]?.points || 0), comment: scores[c.id]?.comment || "" }));
      } else {
        payload.regrade_mode = mode === "ai" ? "ai" : "auto";
      }
      if (feedback) payload.feedback = feedback;
    }
    return runAction(() => api.post(`/grade-reviews/${review.id}/resolve/`, payload), decision === "accept" ? "Review accepted. The grade was revised and the previous grade is kept in the audit history." : "Review rejected. The grade is unchanged.");
  };

  return (
    <div>
      <PageHeader
        eyebrow={`Grading report · ${s.course_code}`}
        title={s.assessment_title}
        lede={`Attempt ${s.attempt_number} · submitted ${new Date(s.submitted_at).toLocaleString()}`}
        actions={<><Link className="btn" to="/grades">← {isStaff ? "Gradebook" : "Grades"}</Link><Link className="btn" to={`/assignments/${s.assessment}`}>Assessment page</Link></>}
      />
      <ErrorBox message={err || sub.error} />
      {msg && <Notice tone="success">{msg}</Notice>}

      {!g && (
        <Card>
          <Empty title="This submission has not been graded yet">{s.is_exam ? "Examination submissions are marked by the course grader." : "Automatic grading could not produce a grade (for example, written work with no AI provider configured). A grader will mark it manually, or the staff panel below can grade it now."}</Empty>
        </Card>
      )}

      {g && (
        <>
          {g.is_ai_assisted && !g.is_finalized && <Notice tone="warning"><strong>AI-assisted grade — not yet final</strong>This result was produced by {g.ai_agent_name}. Review the rubric breakdown, then finalize it or request a review.</Notice>}
          <div className="card grade-hero" style={{ marginBottom: 16 }}>
            <div>
              <div className="audit-watermark">Independent assessment result</div>
              <div className="row" style={{ alignItems: "baseline", gap: 10 }}><span className="grade-score">{Number(g.percentage).toFixed(1)}%</span><span className="grade-letter">{g.letter}</span></div>
              <div className="small">{Number(g.score).toFixed(1)} of {Number(g.max_points)} points</div>
            </div>
            <div className="stack-sm" style={{ flex: 1, minWidth: 220 }}>
              <div className="row">
                {g.is_ai_assisted ? <Badge tone="pending">AI-assisted</Badge> : <Badge tone="outline">Manual grade</Badge>}
                {g.is_finalized ? <Badge tone="success">Finalized {g.finalized_at ? new Date(g.finalized_at).toLocaleDateString() : ""}</Badge> : <Badge tone="warning">Awaiting finalization</Badge>}
                {g.revision_count > 0 && <Badge tone="info">{g.revision_count} revision(s)</Badge>}
                {s.is_late && <Badge tone="error">Late submission</Badge>}
              </div>
              <div className="small">Graded by: {g.graded_by_name}. Grading mode: {g.grading_mode}. {g.ai_agent_name ? `Agent: ${g.ai_agent_name}.` : ""}</div>
              <div className="small">Finalized grades are never silently changed. Every revision is stored in the audit history below.</div>
            </div>
          </div>

          <div className="grid grid-sidebar">
            <div className="stack">
              <Card title="Rubric breakdown" pad={false}>
                {g.components.map((c: any) => (
                  <div className="rubric-row" key={c.id}>
                    <span><b>{c.name}</b> {c.kind && <Badge tone="outline">{c.kind.replace("_", " ")}</Badge>}</span>
                    <span className="pts">{Number(c.points).toFixed(1)} / {Number(c.max_points)}</span>
                    <span className="small">{c.comment}</span>
                  </div>
                ))}
              </Card>

              <Card title={`Feedback${g.feedback?.[0]?.is_ai_generated ? " (AI-generated)" : ""}`}>
                {g.feedback.map((f: any) => (
                  <div key={f.id}>
                    <div className="small" style={{ marginBottom: 6 }}>{f.author_name} · {new Date(f.created_at).toLocaleString()} {f.is_ai_generated && <Badge tone="pending">AI-generated</Badge>}</div>
                    <Markdown text={f.body} />
                  </div>
                ))}
              </Card>

              {s.test_results?.length > 0 && (
                <Card title={`Automated test results — ${s.tests_passed}/${s.tests_total} passed`} pad={false}>
                  {s.test_results.map((t: any) => (
                    <div key={t.id} style={{ padding: "10px 16px", borderBottom: "1px solid var(--border)" }}>
                      <div className="row-between"><b className="small">{t.hidden ? `${t.test_name} (hidden test)` : t.test_name}</b><span className="row"><Badge tone={t.passed ? "success" : "error"}>{t.passed ? "Passed" : "Failed"}</Badge><span className="mono small">{t.runtime_ms} ms</span></span></div>
                      {!t.passed && t.output && <pre style={{ marginTop: 6 }}>{t.output}</pre>}
                      {t.passed && !t.hidden && t.output && <pre style={{ marginTop: 6 }}>{t.output}</pre>}
                    </div>
                  ))}
                </Card>
              )}

              {s.code && (
                <Card title="Submitted source code"><pre>{s.code}</pre></Card>
              )}
              {s.text_answer && (
                <Card title="Written answer"><p style={{ whiteSpace: "pre-wrap" }}>{s.text_answer}</p></Card>
              )}
              {s.files?.length > 0 && (
                <Card title="Attached files">{s.files.map((f: any) => <div key={f.id} className="small mono">{f.filename} ({Math.round(f.size / 1024)} KB)</div>)}</Card>
              )}
            </div>

            <div className="stack">
              {!isStaff && (
                <Card title="Request a grade review">
                  {g.is_finalized || g.is_ai_assisted ? (
                    <>
                      <p className="small">If you believe the grade is wrong, explain why. A reviewer will accept (regrade; the old grade is kept in history) or reject the request.</p>
                      <Field label="Reason for review"><textarea value={reviewReason} onChange={(e) => setReviewReason(e.target.value)} /></Field>
                      <button className="btn btn-primary" disabled={busy || !reviewReason.trim()} onClick={requestReview}>Submit review request</button>
                    </>
                  ) : <p className="small">You can request a review once the grade is finalized or AI-assisted.</p>}
                  {myReviews.map((r: any) => (
                    <div key={r.id} style={{ marginTop: 10, paddingTop: 10, borderTop: "1px solid var(--border)" }}>
                      <Badge tone={r.status === "open" ? "warning" : r.status === "accepted" ? "success" : "outline"}>{r.status}</Badge> <span className="small">{r.reason}</span>
                      {r.resolution && <div className="small">Resolution: {r.resolution}</div>}
                    </div>
                  ))}
                </Card>
              )}

              <Card title="Audit history">
                {(revisions.data || []).length === 0 ? <span className="small">No revisions. The grade has not changed since it was recorded.</span> : (revisions.data || []).map((r: any) => (
                  <div key={r.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                    <div className="small mono">{new Date(r.created_at).toLocaleString()} · {r.changed_by_name || "automated"}</div>
                    <div className="small">{r.reason}</div>
                    <div className="small mono">{r.previous.percentage}% → {r.new.percentage}%</div>
                  </div>
                ))}
              </Card>
            </div>
          </div>
        </>
      )}

      {isStaff && (
        <Card title="Grader panel" className="" >
          <p className="small">Auto mode runs the sandbox tests and rubric heuristics (programming) or uses the AI grader when a provider is configured (written work). AI mode always calls the configured model. Manual mode records a human grade, which is finalized immediately. Finalizing locks the grade; any later change needs an accepted grade review.</p>
          <div className="form-row">
            <Field label="Grading mode">
              <select value={mode} onChange={(e) => setMode(e.target.value)}>
                <option value="auto">Auto — tests + rubric heuristics (or AI if no tests)</option>
                <option value="ai">AI grader — apply rubric with the configured model</option>
                <option value="manual">Manual — enter rubric points</option>
              </select>
            </Field>
            <Field label="Overall feedback"><input type="text" value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Optional comment stored as feedback" /></Field>
          </div>
          {mode === "manual" && (
            <div className="card" style={{ marginBottom: 12 }}>
              {criteria.length === 0 && <div className="req-row small">No rubric criteria found for this assessment. Create a rubric criterion first.</div>}
              {criteria.map((c: any) => (
                <div key={c.id} className="rubric-row">
                  <span><b>{c.name}</b> <span className="small">({c.kind})</span><div className="small">{c.description}</div></span>
                  <span><input type="number" min={0} max={Number(c.max_points)} step="0.5" placeholder={`/${Number(c.max_points)}`} value={scores[c.id]?.points || ""} onChange={(e) => setScores({ ...scores, [c.id]: { ...(scores[c.id] || { comment: "" }), points: e.target.value } })} aria-label={`Points for ${c.name}`} /></span>
                  <span><input type="text" placeholder="Comment" value={scores[c.id]?.comment || ""} onChange={(e) => setScores({ ...scores, [c.id]: { ...(scores[c.id] || { points: "" }), comment: e.target.value } })} aria-label={`Comment for ${c.name}`} /></span>
                </div>
              ))}
            </div>
          )}
          <div className="row">
            <button className="btn btn-primary" disabled={busy} onClick={() => gradeNow(false)}>{busy ? "Working…" : mode === "manual" ? "Save manual grade" : "Run grading"}</button>
            {g && !g.is_finalized && <button className="btn btn-dark" disabled={busy} onClick={finalize}>Finalize grade</button>}
          </div>

          {myReviews.length > 0 && (
            <div style={{ marginTop: 18 }}>
              <div className="divider-label">Grade reviews for this submission</div>
              {myReviews.map((r: any) => (
                <div key={r.id} className="card card-pad" style={{ marginBottom: 10 }}>
                  <div className="row-between"><b className="small">Review #{r.id} — {r.student_name}</b><Badge tone={r.status === "open" ? "warning" : r.status === "accepted" ? "success" : "outline"}>{r.status}</Badge></div>
                  <p className="small" style={{ margin: "6px 0" }}>Reason: {r.reason}</p>
                  {r.status === "open" ? (
                    <>
                      <Field label="Resolution note"><input type="text" value={resolution} onChange={(e) => setResolution(e.target.value)} /></Field>
                      <p className="small">On accept, the "Grading mode" above is used: Manual sends your rubric points; Auto or AI re-grades with that mode. The previous grade is archived.</p>
                      <div className="row">
                        <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => resolveReview(r, "accept")}>Accept and revise grade</button>
                        <button className="btn btn-sm" disabled={busy} onClick={() => resolveReview(r, "reject")}>Reject review</button>
                      </div>
                    </>
                  ) : <p className="small" style={{ marginBottom: 0 }}>Resolution: {r.resolution || "—"} ({r.resolved_by_name})</p>}
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
