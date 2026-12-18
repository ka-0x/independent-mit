import { useEffect, useMemo, useState } from "react";
import { useApi } from "../hooks/useApi";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Modal, Notice, PageHeader } from "../components/ui";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const DAYS_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const START_H = 8;
const END_H = 23;
const PX_PER_H = 58;

function toMin(t: string) { const [h, m] = t.split(":").map(Number); return h * 60 + (m || 0); }
function fmt(min: number) { return `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`; }

export default function ClassPlanner() {
  const terms = useApi<any>("/terms/");
  const [termId, setTermId] = useState<number | null>(null);
  const termList = results(terms.data);
  const currentTerm = termList.find((t: any) => t.id === termId) || termList.find((t: any) => t.is_current) || termList[0];

  const timetables = useApi<any>(termId ? `/timetables/?term=${termId}` : null, [termId]);
  const offerings = useApi<any>(termId ? `/offerings/?term=${termId}` : null, [termId]);
  const [ttId, setTtId] = useState<number | null>(null);
  const ttList = results(timetables.data);
  const active = ttList.find((t: any) => t.id === ttId) || ttList[0] || null;

  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [studyOpen, setStudyOpen] = useState(false);
  const [study, setStudy] = useState({ title: "", day_of_week: 5, start_time: "09:00", end_time: "10:30", location: "", notes: "" });
  const [genOpen, setGenOpen] = useState(false);
  const [genSelection, setGenSelection] = useState<number[]>([]);
  const [genResult, setGenResult] = useState<any>(null);

  useEffect(() => { if (!termId && currentTerm) setTermId(currentTerm.id); }, [termList]);

  const refresh = () => timetables.reload();
  const entries: any[] = active?.entries || [];
  const conflicts = useMemo(() => {
    const out: [any, any][] = [];
    for (let i = 0; i < entries.length; i++) for (let j = i + 1; j < entries.length; j++) {
      const a = entries[i], b = entries[j];
      if (a.day_of_week === b.day_of_week && toMin(a.start_time) < toMin(b.end_time) && toMin(b.start_time) < toMin(a.end_time)) out.push([a, b]);
    }
    return out;
  }, [entries]);
  const conflictIds = new Set(conflicts.flatMap(([a, b]) => [a.id, b.id]));

  const createTimetable = async () => {
    if (!termId) return;
    setBusy(true); setErr(null);
    try { const t = await api.post("/timetables/", { term: termId, name: `${currentTerm.name} timetable` }); setTtId(t.id); refresh(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const addMeeting = async (meetingId: number) => {
    if (!active) { setErr("Create a timetable first."); return; }
    setBusy(true); setErr(null); setMsg(null);
    try { await api.post("/timetable-entries/", { timetable: active.id, meeting: meetingId }); setMsg("Session added. Conflicts are highlighted in red."); refresh(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const removeEntry = async (id: number) => { await api.del(`/timetable-entries/${id}/`); refresh(); };

  const addStudy = async () => {
    if (!active) return;
    setBusy(true); setErr(null);
    try {
      await api.post("/timetable-entries/", { timetable: active.id, kind: "study", title: study.title || "Personal study session", day_of_week: Number(study.day_of_week), start_time: study.start_time, end_time: study.end_time, location: study.location, notes: study.notes });
      setStudyOpen(false); setStudy({ ...study, title: "" }); refresh();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const generate = async () => {
    if (!termId) return;
    setBusy(true); setErr(null); setGenResult(null);
    try {
      const res = await api.post("/timetables/generate-schedules/", { term: termId, offerings: genSelection, limit: 8 });
      setGenResult(res);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const applySchedule = async (sched: any) => {
    if (!active) return;
    setBusy(true); setErr(null);
    try {
      // Replace non-custom entries with the generated schedule.
      for (const e of entries.filter((x) => !x.is_custom)) await api.del(`/timetable-entries/${e.id}/`);
      for (const s of sched) for (const m of s.meetings) await api.post("/timetable-entries/", { timetable: active.id, meeting: m.id });
      setGenOpen(false); setMsg("Conflict-free schedule applied to your timetable."); refresh();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const hours = Array.from({ length: END_H - START_H }, (_, i) => START_H + i);
  const dayMeetings = (offering: any) => offering.meetings || [];

  return (
    <div>
      <PageHeader
        eyebrow="Application 01"
        title="Class Planner"
        lede="Build a weekly timetable from real course meeting data. Detect overlaps, compare options, and generate conflict-free schedules. Asynchronous courses use personal study sessions."
        actions={<>
          <select value={termId || ""} onChange={(e) => { setTermId(Number(e.target.value)); setTtId(null); }} style={{ width: "auto" }} aria-label="Term">
            {termList.map((t: any) => <option key={t.id} value={t.id}>{t.name}{t.is_current ? " · current" : ""}</option>)}
          </select>
          {active && <button className="btn" onClick={() => setStudyOpen(true)}>+ Study session</button>}
          <button className="btn btn-primary" onClick={() => { setGenOpen(true); setGenResult(null); }}>Generate schedules</button>
        </>}
      />
      <ErrorBox message={err || timetables.error} />
      {msg && <Notice tone="success">{msg}</Notice>}
      {conflicts.length > 0 && (
        <Notice tone="error">
          <strong>{conflicts.length} timetable conflict(s) detected</strong>
          {conflicts.map(([a, b], i) => <div key={i}>{a.title} ({DAYS[a.day_of_week]} {a.start_time.slice(0, 5)}–{a.end_time.slice(0, 5)}) overlaps {b.title} ({DAYS[b.day_of_week]} {b.start_time.slice(0, 5)}–{b.end_time.slice(0, 5)})</div>)}
        </Notice>
      )}

      {!active && !timetables.loading && (
        <Card><Empty title="No timetable for this term yet">Create one, then add lecture, recitation and laboratory sessions from the offerings list.</Empty>
          <div className="row" style={{ justifyContent: "center" }}><button className="btn btn-primary" disabled={busy || !termId} onClick={createTimetable}>Create timetable for {currentTerm?.name || "term"}</button></div>
        </Card>
      )}

      <div className="grid" style={{ gridTemplateColumns: "minmax(0, 1fr) 330px", alignItems: "start" }}>
        <div>
          {active && (
            <Card title={`${active.name} — weekly view`} pad={false} actions={<span className="small">{entries.length} sessions {conflicts.length ? `· ${conflicts.length} conflicts` : "· no conflicts"}</span>}>
              <div className="timetable" style={{ border: 0, borderRadius: 0 }}>
                <div className="tt-corner">Time</div>
                {DAYS.map((d, i) => <div className="tt-day" key={d}>{d}<small>{currentTerm ? new Date(currentTerm.start_date + "T00:00:00").toLocaleDateString([], { month: "short", day: "numeric" }) : ""}</small></div>)}
                <div style={{ background: "var(--surface-2)" }}>
                  {hours.map((h) => <div key={h} className="tt-hour" style={{ height: PX_PER_H }}>{fmt(h * 60)}</div>)}
                </div>
                {DAYS.map((_, day) => (
                  <div key={day} style={{ position: "relative", height: hours.length * PX_PER_H, borderLeft: "1px solid var(--border)", backgroundImage: `repeating-linear-gradient(to bottom, var(--grid-line) 0, var(--grid-line) 1px, transparent 1px, transparent ${PX_PER_H}px)` }}>
                    {entries.filter((e) => e.day_of_week === day).map((e) => {
                      const top = ((toMin(e.start_time) - START_H * 60) / 60) * PX_PER_H;
                      const height = Math.max(22, ((toMin(e.end_time) - toMin(e.start_time)) / 60) * PX_PER_H);
                      return (
                        <div key={e.id} className={`tt-event kind-${e.kind} ${conflictIds.has(e.id) ? "conflict" : ""}`} style={{ top: Math.max(0, top), height }} title={`${e.title} — ${e.start_time.slice(0, 5)}–${e.end_time.slice(0, 5)} ${e.location || ""}`} onClick={() => window.confirm(`Remove "${e.title}" from the timetable?`) && removeEntry(e.id)}>
                          <b>{e.course_code ? `${e.course_code} · ` : ""}{e.title}</b>
                          <span>{e.start_time.slice(0, 5)}–{e.end_time.slice(0, 5)}{e.location ? ` · ${e.location}` : ""}</span>
                        </div>
                      );
                    })}
                  </div>
                ))}
              </div>
              <div className="small" style={{ padding: "8px 14px", borderTop: "1px solid var(--border)" }}>Click a session block to remove it. Click "Study session" to add a personal block for asynchronous work or exam preparation.</div>
            </Card>
          )}
        </div>

        <div className="stack">
          <Card title="Course offerings" pad={false}>
            {offerings.loading && <Loading />}
            {!offerings.loading && results(offerings.data).length === 0 && <Empty title="No offerings in this term" />}
            {results(offerings.data).map((o: any) => (
              <div key={o.id} style={{ padding: "10px 14px", borderBottom: "1px solid var(--border)" }}>
                <div className="row-between"><div><span className="course-code">{o.course_code}</span> <Badge tone="outline">§{o.section}</Badge></div><span className="small">{o.modality.replace("_", " ")}</span></div>
                <div className="small" style={{ marginBottom: 4 }}>{o.course_title}</div>
                {dayMeetings(o).length === 0 && <div className="small">Asynchronous — use a personal study session.</div>}
                {dayMeetings(o).map((m: any) => (
                  <div key={m.id} className="row-between" style={{ fontSize: "var(--text-xs)", padding: "3px 0" }}>
                    <span><Badge tone={m.kind === "lecture" ? "red" : m.kind === "lab" ? "info" : "pending"}>{m.kind_label}{m.notes ? ` ${m.notes}` : ""}</Badge> <span className="mono">{DAYS[m.day_of_week]} {m.start_time.slice(0, 5)}–{m.end_time.slice(0, 5)}</span></span>
                    <button className="btn btn-sm" disabled={!active} onClick={() => addMeeting(m.id)}>Add</button>
                  </div>
                ))}
              </div>
            ))}
          </Card>
        </div>
      </div>

      {studyOpen && (
        <Modal title="Add personal study session" onClose={() => setStudyOpen(false)} footer={<><button className="btn" onClick={() => setStudyOpen(false)}>Cancel</button><button className="btn btn-primary" disabled={busy} onClick={addStudy}>Add session</button></>}>
          <Field label="Title"><input type="text" value={study.title} onChange={(e) => setStudy({ ...study, title: e.target.value })} placeholder="e.g. 6.101 recursion practice" /></Field>
          <div className="form-row">
            <Field label="Day"><select value={study.day_of_week} onChange={(e) => setStudy({ ...study, day_of_week: Number(e.target.value) })}>{DAYS_FULL.map((d, i) => <option key={d} value={i}>{d}</option>)}</select></Field>
            <div />
            <Field label="Start"><input type="time" value={study.start_time} onChange={(e) => setStudy({ ...study, start_time: e.target.value })} /></Field>
            <Field label="End"><input type="time" value={study.end_time} onChange={(e) => setStudy({ ...study, end_time: e.target.value })} /></Field>
          </div>
          <Field label="Location / link"><input type="text" value={study.location} onChange={(e) => setStudy({ ...study, location: e.target.value })} /></Field>
          <Field label="Notes"><input type="text" value={study.notes} onChange={(e) => setStudy({ ...study, notes: e.target.value })} /></Field>
        </Modal>
      )}

      {genOpen && (
        <Modal title="Generate conflict-free schedules" onClose={() => setGenOpen(false)} footer={<button className="btn" onClick={() => setGenOpen(false)}>Close</button>}>
          <p className="small">Select the offerings you want. The solver picks one lecture set, one recitation section (if any) and one lab section (if any) per course, and returns combinations with no overlapping times.</p>
          {results(offerings.data).map((o: any) => (
            <label key={o.id} className="row" style={{ padding: "5px 0", gap: 8, fontSize: "var(--text-sm)" }}>
              <input type="checkbox" checked={genSelection.includes(o.id)} onChange={() => setGenSelection((s) => s.includes(o.id) ? s.filter((x) => x !== o.id) : [...s, o.id])} />
              <span className="mono">{o.course_code}</span> §{o.section} — {o.course_title} {o.meetings?.length === 0 && <Badge tone="outline">async</Badge>}
            </label>
          ))}
          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn btn-primary" disabled={busy || genSelection.length === 0} onClick={generate}>{busy ? "Solving…" : "Generate schedules"}</button>
          </div>
          {genResult && (
            <div style={{ marginTop: 16 }}>
              {genResult.message && <Notice tone="warning">{genResult.message}</Notice>}
              {genResult.schedules?.map((sched: any, i: number) => (
                <div key={i} className="card card-pad" style={{ marginBottom: 10 }}>
                  <div className="row-between"><b>Option {i + 1}</b><button className="btn btn-sm btn-primary" onClick={() => applySchedule(sched)}>Apply to timetable</button></div>
                  <div className="small mono" style={{ marginTop: 6 }}>
                    {sched.flatMap((s: any) => s.meetings.map((m: any) => `${s.course_code} ${m.kind_label}${m.kind === "recitation" || m.kind === "lab" ? "" : ""} ${DAYS[m.day_of_week]} ${m.start_time.slice(0, 5)}–${m.end_time.slice(0, 5)}`)).join(" · ")}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
