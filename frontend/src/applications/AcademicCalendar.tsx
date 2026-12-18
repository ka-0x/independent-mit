import { useMemo, useState } from "react";
import { useApi } from "../hooks/useApi";
import { api, apiBase, results } from "../services/api";
import { Badge, Card, ErrorBox, Field, Loading, Modal, Notice, PageHeader, Tabs } from "../components/ui";

const KIND_LABEL: Record<string, string> = { lecture: "Lecture", recitation: "Recitation", lab: "Laboratory", study: "Study", exam: "Examination", holiday: "Holiday", milestone: "Milestone", personal: "Personal", deadline: "Deadline", office_hours: "Office hours" };

function iso(d: Date) { return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; }

export default function AcademicCalendar() {
  const [view, setView] = useState("month");
  const [cursor, setCursor] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1); });
  const [selectedDay, setSelectedDay] = useState<string>(iso(new Date()));
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState({ title: "", kind: "study", date: iso(new Date()), start: "09:00", end: "10:30", location: "", description: "" });
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [icsText, setIcsText] = useState("");
  const [busy, setBusy] = useState(false);

  const rangeStart = view === "month" ? new Date(cursor.getFullYear(), cursor.getMonth() - 1, 1) : new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() - 7);
  const rangeEnd = view === "month" ? new Date(cursor.getFullYear(), cursor.getMonth() + 2, 0) : new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() + 14);
  const events = useApi<any>(`/calendar/events/?start=${iso(rangeStart)}T00:00:00&end=${iso(rangeEnd)}T23:59:59`, [iso(rangeStart), iso(rangeEnd)]);
  const manual = useApi<any>("/calendar-events/");

  const all: any[] = events.data?.events || [];
  const byDay = useMemo(() => {
    const map: Record<string, any[]> = {};
    for (const e of all) {
      if (!e.starts_at) continue;
      const key = iso(new Date(e.starts_at));
      (map[key] ||= []).push(e);
    }
    return map;
  }, [all]);

  const monthDays = useMemo(() => {
    const first = new Date(cursor.getFullYear(), cursor.getMonth(), 1);
    const start = new Date(first); start.setDate(1 - ((first.getDay() + 6) % 7));
    return Array.from({ length: 42 }, (_, i) => { const d = new Date(start); d.setDate(start.getDate() + i); return d; });
  }, [cursor]);

  const weekDays = useMemo(() => {
    const base = new Date(cursor); const start = new Date(base); start.setDate(base.getDate() + new Date().getDay() * 0);
    return Array.from({ length: 7 }, (_, i) => { const d = new Date(cursor); d.setDate(cursor.getDate() - ((cursor.getDay() + 6) % 7) + i); return d; });
  }, [cursor]);

  const today = iso(new Date());

  const saveEvent = async () => {
    setBusy(true); setErr(null);
    try {
      await api.post("/calendar-events/", { title: form.title, kind: form.kind, starts_at: new Date(`${form.date}T${form.start}:00`).toISOString(), ends_at: new Date(`${form.date}T${form.end}:00`).toISOString(), all_day: false, location: form.location, description: form.description });
      setModal(false); setMsg("Event added to your calendar."); events.reload(); manual.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const deleteManual = async (ev: any) => {
    if (!ev.editable_id) return;
    if (!window.confirm(`Delete "${ev.title}"?`)) return;
    await api.del(`/calendar-events/${ev.editable_id}/`); events.reload(); manual.reload();
  };

  const exportIcs = async () => {
    try {
      const res = await fetch(`${apiBase()}/calendar/export-ics/`, { headers: { Authorization: `Bearer ${JSON.parse(localStorage.getItem("imit_tokens") || "{}").access}` } });
      const blob = await res.blob();
      const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = "independent-mit-calendar.ics"; a.click(); URL.revokeObjectURL(url);
    } catch { setErr("Could not export the calendar."); }
  };

  const importIcs = async () => {
    setBusy(true); setErr(null);
    try { const res = await api.post("/calendar/import-ics/", { content: icsText }); setMsg(`Imported ${res.imported} event(s); skipped ${res.skipped_duplicates} duplicate(s).`); setImportOpen(false); setIcsText(""); events.reload(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const label = cursor.toLocaleDateString([], { month: "long", year: "numeric" });
  const move = (n: number) => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + n, 1));
  const selectedEvents = byDay[selectedDay] || [];

  const EventChip = ({ e }: any) => (
    <button className={`cal-ev kind-${e.kind}`} title={`${e.title}${e.starts_at ? ` · ${new Date(e.starts_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : ""}`} onClick={(ev) => { ev.stopPropagation(); if (e.editable_id) deleteManual(e); else setSelectedDay(iso(new Date(e.starts_at))); }}>
      {e.starts_at ? new Date(e.starts_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) + " " : ""}{e.title}
    </button>
  );

  return (
    <div>
      <PageHeader
        eyebrow="Application 05"
        title="Academic Calendar"
        lede="One calendar for terms, class meetings, deadlines, examinations, office hours and personal study sessions. Events come directly from the source applications; duplicates are removed."
        actions={<>
          <button className="btn" onClick={exportIcs}>Export ICS</button>
          <button className="btn" onClick={() => setImportOpen(true)}>Import ICS</button>
          <button className="btn btn-primary" onClick={() => { setForm({ ...form, date: selectedDay }); setModal(true); }}>+ Add event</button>
        </>}
      />
      <ErrorBox message={err || events.error} onRetry={events.reload} />
      {msg && <Notice tone="success">{msg}</Notice>}

      <Tabs active={view} onChange={setView} tabs={[{ id: "month", label: "Month" }, { id: "week", label: "Week" }, { id: "agenda", label: "Agenda" }]} />

      <div className="row-between" style={{ marginBottom: 12 }}>
        <div className="row">
          <button className="btn btn-sm" onClick={() => view === "month" ? move(-1) : setCursor(new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() - 7))}>← Previous</button>
          <button className="btn btn-sm" onClick={() => { const d = new Date(); setCursor(new Date(d.getFullYear(), d.getMonth(), 1)); setSelectedDay(iso(d)); }}>Today</button>
          <button className="btn btn-sm" onClick={() => view === "month" ? move(1) : setCursor(new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() + 7))}>Next →</button>
        </div>
        <h2 style={{ margin: 0, fontFamily: "var(--font-serif)" }}>{view === "week" ? `${weekDays[0].toLocaleDateString([], { month: "short", day: "numeric" })} – ${weekDays[6].toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })}` : label}</h2>
        <div className="row small">
          <span className="badge badge-red">Lecture</span><span className="badge badge-error">Deadline/Exam</span><span className="badge badge-info">Milestone</span><span className="badge badge-success">Study</span>
        </div>
      </div>

      {events.loading && !events.data && <Loading />}

      {view === "month" && (
        <div className="card" style={{ overflow: "hidden" }}>
          <div className="cal-grid">
            {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <div className="cal-dow" key={d}>{d}</div>)}
            {monthDays.map((d) => {
              const key = iso(d); const list = byDay[key] || [];
              return (
                <div key={key} className={`cal-cell ${d.getMonth() !== cursor.getMonth() ? "out" : ""} ${key === today ? "today" : ""}`} onClick={() => setSelectedDay(key)} style={{ cursor: "pointer" }}>
                  <span className="cal-num">{d.getDate()}</span>
                  {list.slice(0, 3).map((e) => <EventChip key={e.id} e={e} />)}
                  {list.length > 3 && <div className="small" style={{ marginTop: 2 }}>+{list.length - 3} more</div>}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {view === "week" && (
        <div className="grid" style={{ gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 8 }}>
          {weekDays.map((d) => {
            const key = iso(d); const list = (byDay[key] || []).sort((a: any, b: any) => (a.starts_at || "").localeCompare(b.starts_at || ""));
            return (
              <div className="card" key={key} style={{ borderTop: key === today ? "3px solid var(--imit-cardinal)" : undefined }}>
                <div className="card-head" style={{ padding: "8px 10px" }}><h3 style={{ fontSize: "var(--text-sm)" }}>{d.toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" })}</h3></div>
                <div style={{ padding: "6px 8px", minHeight: 120 }}>
                  {list.length === 0 && <span className="small">—</span>}
                  {list.map((e: any) => <EventChip key={e.id} e={e} />)}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {view === "agenda" && (
        <Card title="Agenda (next 30 days)">
          {all.filter((e: any) => e.starts_at && new Date(e.starts_at) >= new Date(Date.now() - 86400000)).sort((a: any, b: any) => a.starts_at.localeCompare(b.starts_at)).slice(0, 60).map((e: any) => (
            <div key={e.id} className="row-between" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
              <div><Badge tone={e.kind === "deadline" || e.kind === "exam" ? "error" : e.kind === "lecture" ? "red" : "outline"}>{KIND_LABEL[e.kind] || e.kind}</Badge> <b style={{ fontSize: "var(--text-sm)" }}>{e.title}</b> {e.location && <span className="small">· {e.location}</span>}</div>
              <div className="row"><span className="small mono">{new Date(e.starts_at).toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}</span>{e.editable_id && <button className="btn btn-sm btn-danger" onClick={() => deleteManual(e)}>Delete</button>}</div>
            </div>
          ))}
        </Card>
      )}

      <Card title={`Selected day — ${selectedDay}`}>
        {selectedEvents.length === 0 && <span className="small">No events on this day. Use "+ Add event" to create a study session or personal reminder.</span>}
        {selectedEvents.sort((a: any, b: any) => (a.starts_at || "").localeCompare(b.starts_at || "")).map((e: any) => (
          <div key={e.id} className="row-between" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
            <div>
              <Badge tone="outline">{KIND_LABEL[e.kind] || e.kind}</Badge> <b>{e.title}</b>
              <div className="small">{e.starts_at ? `${new Date(e.starts_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} – ${new Date(e.ends_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : "Recurring weekly"} {e.location ? `· ${e.location}` : ""} {e.source ? `· source: ${e.source}` : ""}</div>
              {e.description && <div className="small" style={{ maxWidth: "80ch" }}>{e.description}</div>}
            </div>
            {e.editable_id && <button className="btn btn-sm btn-danger" onClick={() => deleteManual(e)}>Delete</button>}
          </div>
        ))}
      </Card>

      {modal && (
        <Modal title="Add calendar event" onClose={() => setModal(false)} footer={<><button className="btn" onClick={() => setModal(false)}>Cancel</button><button className="btn btn-primary" disabled={busy || !form.title} onClick={saveEvent}>{busy ? "Saving…" : "Add event"}</button></>}>
          <Field label="Title"><input type="text" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
          <div className="form-row">
            <Field label="Type"><select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{["study", "personal", "holiday", "milestone", "exam", "office_hours"].map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}</select></Field>
            <Field label="Date"><input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></Field>
            <Field label="Start time"><input type="time" value={form.start} onChange={(e) => setForm({ ...form, start: e.target.value })} /></Field>
            <Field label="End time"><input type="time" value={form.end} onChange={(e) => setForm({ ...form, end: e.target.value })} /></Field>
          </div>
          <Field label="Location"><input type="text" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} /></Field>
          <Field label="Description"><textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        </Modal>
      )}

      {importOpen && (
        <Modal title="Import an ICS file" onClose={() => setImportOpen(false)} footer={<><button className="btn" onClick={() => setImportOpen(false)}>Cancel</button><button className="btn btn-primary" disabled={busy || !icsText.trim()} onClick={importIcs}>{busy ? "Importing…" : "Import"}</button></>}>
          <Field label="Paste ICS content" hint="Events with a UID that already exists are skipped, so you can import the same file twice safely.">
            <textarea className="code" style={{ minHeight: 180 }} value={icsText} onChange={(e) => setIcsText(e.target.value)} placeholder="BEGIN:VCALENDAR…" />
          </Field>
        </Modal>
      )}
    </div>
  );
}
