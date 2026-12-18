import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Notice, PageHeader } from "../components/ui";

function useCountdown(endsAt: string | null) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  if (!endsAt) return null;
  const left = Math.max(0, Math.floor((new Date(endsAt).getTime() - now) / 1000));
  return { left, text: `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")}`, expired: left <= 0 };
}

export default function AssignmentDetail() {
  const { id } = useParams();
  const { isStaff } = useAuth();
  const a = useApi<any>(`/assessments/${id}/`, [id]);
  const subs = useApi<any>(`/submissions/?assessment=${id}`, [id]);
  const [code, setCode] = useState("");
  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [session, setSession] = useState<any>(null);
  const [ack, setAck] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const initialized = useRef(false);
  const countdown = useCountdown(session?.ends_at || null);

  useEffect(() => {
    if (a.data && !initialized.current) {
      initialized.current = true;
      setCode(a.data.starter_code || "");
    }
  }, [a.data]);

  useEffect(() => {
    if (countdown?.expired) setMsg("The examination time limit has been reached. Submit immediately or the attempt expires.");
  }, [countdown?.expired]);

  const assessment = a.data;
  if (a.loading && !assessment) return <Loading label="Loading assessment…" />;
  if (a.error || !assessment) return <ErrorBox message={a.error || "Assessment not found"} onRetry={a.reload} />;

  const isExam = !!assessment.time_limit_minutes;
  const mySubs = results(subs.data).filter((s: any) => s.student === subs.data?.results?.[0]?.student ? true : true);
  const allowed: string[] = assessment.submission_types || [];
  const attemptsUsed = results(subs.data).length;
  const attemptsLeft = Math.max(0, assessment.max_attempts - attemptsUsed);
  const duePassed = assessment.due_at && new Date(assessment.due_at) < new Date();

  const startExam = async () => {
    setBusy(true); setErr(null); setMsg(null);
    try {
      const s = await api.post("/exam-sessions/start/", { assessment: assessment.id, rules_acknowledged: ack });
      setSession(s);
      setMsg(`Examination session started. You have ${assessment.time_limit_minutes} minutes. Submit before the timer reaches zero.`);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const submit = async () => {
    if (!window.confirm("Submit this attempt? You can check your results and feedback afterwards.")) return;
    setBusy(true); setErr(null); setMsg(null);
    try {
      const fd = new FormData();
      if (code.trim()) fd.append("code", code);
      if (text.trim()) fd.append("text_answer", text);
      files.forEach((f) => fd.append("files", f));
      fd.append("language", assessment.language || "python");
      const res = await api.upload(`/assessments/${assessment.id}/submit/`, fd);
      setMsg(res.auto_graded ? `Submitted. Automated grading finished: ${res.submission.grade?.percentage}% (AI-assisted, awaiting finalization).` : `Submitted. ${res.message || "A grader will review your work."}`);
      setText(""); setFiles([]); setSession(null);
      subs.reload(); a.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const canSubmit = attemptsLeft > 0 && (!isExam || session) && (code.trim() || text.trim() || files.length > 0);

  return (
    <div>
      <PageHeader
        eyebrow={`${assessment.course_code} · ${assessment.kind_label}`}
        title={assessment.title}
        lede={assessment.description}
        actions={<><Link className="btn" to={`/courses/${assessment.course}`}>← Course workspace</Link>{isStaff && <Link className="btn" to="/grades">Gradebook</Link>}</>}
      />
      <ErrorBox message={err || a.error} />
      {msg && <Notice tone="success">{msg}</Notice>}

      <div className="grid grid-sidebar">
        <div className="stack">
          <Card title="Instructions">
            <p style={{ whiteSpace: "pre-wrap" }}>{assessment.instructions || "No instructions recorded."}</p>
            <div className="row">
              <Badge tone="outline">{assessment.max_points} points</Badge>
              <Badge tone={duePassed ? "error" : "info"}>Due {assessment.due_at ? new Date(assessment.due_at).toLocaleString() : "—"}</Badge>
              <Badge tone="outline">Max attempts: {assessment.max_attempts}</Badge>
              {assessment.language && <Badge tone="outline">Language: {assessment.language}</Badge>}
              {isExam && <Badge tone="error">Timed: {assessment.time_limit_minutes} minutes</Badge>}
              {duePassed && (assessment.allow_late ? <Badge tone="warning">Late submissions accepted (penalty {assessment.late_penalty_percent}%)</Badge> : <Badge tone="error">Late submissions closed</Badge>)}
            </div>
          </Card>

          {assessment.rubric_detail && (
            <Card title="Marking rubric" pad={false}>
              <div className="rubric-row" style={{ background: "var(--surface-2)", fontWeight: 650 }}><span>Criterion</span><span className="pts">Points</span><span>What is assessed</span></div>
              {assessment.rubric_detail.criteria.map((c: any) => (
                <div className="rubric-row" key={c.id}><span><b>{c.name}</b> <Badge tone="outline">{c.kind}</Badge></span><span className="pts">{Number(c.max_points)}</span><span className="small">{c.description}</span></div>
              ))}
            </Card>
          )}

          {assessment.tests_public?.length > 0 && (
            <Card title="Sample tests (visible)">
              {assessment.tests_public.map((t: any, i: number) => (
                <div key={i} style={{ padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
                  <b className="small">{t.name}</b>{t.stdin ? <pre style={{ margin: "4px 0 0" }}>{t.stdin}</pre> : <span className="small"> (no stdin)</span>}
                </div>
              ))}
              <p className="small" style={{ marginTop: 8, marginBottom: 0 }}>Hidden tests also exist. They check edge cases and are run when you submit.</p>
            </Card>
          )}

          {isExam && (
            <Card title="Examination session">
              {!session && (
                <>
                  <Notice tone="warning"><strong>Examination rules</strong>This is a timed, individual attempt. The timer starts when you begin and cannot be paused. One submission ends the attempt. After the time limit the attempt expires and cannot be submitted. This is an independent practice examination, not an official MIT examination.</Notice>
                  <label className="row" style={{ gap: 8, marginBottom: 10 }}><input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} /> I have read the rules and I am ready to start the timed attempt.</label>
                  <button className="btn btn-primary" disabled={busy || !ack || attemptsLeft === 0} onClick={startExam}>{busy ? "Starting…" : attemptsLeft === 0 ? "No attempts remaining" : "Start examination session"}</button>
                </>
              )}
              {session && countdown && (
                <div className="row-between">
                  <div><Badge tone={countdown.expired ? "error" : "warning"}>Time remaining</Badge> <span className="mono" style={{ fontSize: "1.6rem", fontWeight: 700 }}>{countdown.text}</span></div>
                  <span className="small">Attempt {session.attempt_number} · ends {new Date(session.ends_at).toLocaleTimeString()}</span>
                </div>
              )}
            </Card>
          )}

          <Card title={`Submit attempt ${attemptsUsed + 1}`}>
            {attemptsLeft === 0 && <Notice tone="warning">No attempts remain for this assessment.</Notice>}
            {allowed.includes("code") && (
              <Field label="Source code">
                <textarea className="code" style={{ minHeight: 240 }} value={code} onChange={(e) => setCode(e.target.value)} spellCheck={false} />
              </Field>
            )}
            {allowed.includes("text") && (
              <Field label={isExam ? "Examination answers" : "Written answer / proof"}>
                <textarea style={{ minHeight: 200 }} value={text} onChange={(e) => setText(e.target.value)} />
              </Field>
            )}
            {(allowed.includes("pdf") || allowed.includes("archive")) && (
              <Field label="Upload files" hint={`Allowed: ${allowed.includes("archive") ? "PDF, source code, project archives (.zip)" : "PDF documents"} (max 20 MB each). Handwritten work: scan to PDF.`}>
                <input type="file" multiple onChange={(e) => setFiles(Array.from(e.target.files || []))} />
              </Field>
            )}
            {files.length > 0 && <div className="small" style={{ marginBottom: 8 }}>Selected: {files.map((f) => `${f.name} (${Math.round(f.size / 1024)} KB)`).join(", ")}</div>}
            <div className="row">
              <button className="btn btn-primary" disabled={busy || !canSubmit} onClick={submit}>{busy ? "Submitting…" : "Submit attempt"}</button>
              <span className="small">{isExam && !session ? "Start the examination session before submitting." : attemptsLeft > 0 ? `${attemptsLeft} attempt(s) remain.` : ""}</span>
            </div>
          </Card>
        </div>

        <div className="stack">
          <Card title="Your attempts" pad={false}>
            {subs.loading && <Loading />}
            {!subs.loading && results(subs.data).length === 0 && <div className="empty">No submissions yet.</div>}
            {results(subs.data).map((s: any) => (
              <div key={s.id} style={{ padding: "10px 14px", borderBottom: "1px solid var(--border)" }}>
                <div className="row-between">
                  <b className="small">Attempt {s.attempt_number}</b>
                  <Badge tone={s.status === "finalized" ? "success" : s.status === "graded" ? "pending" : "outline"}>{s.status.replace("_", " ")}</Badge>
                </div>
                <div className="small mono">{new Date(s.submitted_at).toLocaleString()} {s.is_late && "· LATE"}</div>
                {s.tests_total > 0 && <div className="small">Tests: {s.tests_passed}/{s.tests_total}</div>}
                {s.grade && (
                  <div className="row" style={{ marginTop: 6 }}>
                    <span className="mono" style={{ fontWeight: 700 }}>{Number(s.grade.percentage).toFixed(1)}% ({s.grade.letter})</span>
                    {s.grade.is_ai_assisted && <Badge tone="pending">AI-assisted</Badge>}
                    {s.grade.is_finalized && <Badge tone="success">Finalized</Badge>}
                    <Link className="btn btn-sm" to={`/grades/${s.id}`}>Grading report</Link>
                  </div>
                )}
              </div>
            ))}
          </Card>
          {!isExam && duePassed && <Notice tone="warning"><strong>Deadline passed</strong>{assessment.allow_late ? "Late submissions are accepted and marked late." : "This assessment no longer accepts submissions."}</Notice>}
        </div>
      </div>
    </div>
  );
}
