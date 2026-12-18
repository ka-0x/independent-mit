import { useState } from "react";
import { useApi } from "../hooks/useApi";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Modal, Notice, PageHeader } from "../components/ui";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function nextDateFor(dayOfWeek: number, time: string) {
  // Slot times are stored and validated in UTC by the API. Find the next
  // occurrence of the weekday in UTC, then let the local date/time input show
  // the equivalent local time for the user's browser.
  const now = new Date();
  const [h, m] = time.split(":").map(Number);
  for (let add = 0; add < 8; add++) {
    const day = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + add));
    const candidate = new Date(Date.UTC(day.getUTCFullYear(), day.getUTCMonth(), day.getUTCDate(), h, m));
    if (((candidate.getUTCDay() + 6) % 7) === dayOfWeek && candidate > now) return candidate;
  }
  return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 7, h, m));
}

function toLocalInput(d: Date) {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function OfficeHours() {
  const slots = useApi<any>("/office-hour-slots/");
  const bookings = useApi<any>("/office-hour-bookings/");
  const courses = useApi<any>("/courses/?ordering=code");
  const [bookSlot, setBookSlot] = useState<any>(null);
  const [form, setForm] = useState({ starts_at: "", topic: "", notes: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const courseList = results(courses.data);
  const slotList = results(slots.data);
  const myBookings = results(bookings.data);
  const courseFilter = "";
  const [filter, setFilter] = useState("");

  const openBook = (s: any) => {
    setBookSlot(s); setErr(null);
    setForm({ starts_at: toLocalInput(nextDateFor(s.day_of_week, s.start_time.slice(0, 5))), topic: "", notes: "" });
  };

  const book = async () => {
    setBusy(true); setErr(null);
    try {
      await api.post("/office-hour-bookings/", { slot: bookSlot.id, starts_at: new Date(form.starts_at).toISOString(), topic: form.topic, notes: form.notes });
      setBookSlot(null); setMsg("Appointment booked. It is recorded in your academic conversation history."); bookings.reload(); slots.reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const cancel = async (b: any) => { if (!window.confirm("Cancel this appointment?")) return; await api.post(`/office-hour-bookings/${b.id}/cancel/`); bookings.reload(); slots.reload(); };

  const visible = slotList.filter((s: any) => !filter || String(s.course) === filter);

  return (
    <div>
      <PageHeader eyebrow="Application 11 — Office Hours" title="Office Hours" lede="Book an appointment with a Teaching Assistant or Professor agent. Choose a time inside a published office-hour slot and state your topic." />
      <ErrorBox message={err || slots.error} />
      {msg && <Notice tone="success">{msg}</Notice>}

      <div className="filter-bar">
        <select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter by course"><option value="">All courses</option>{courseList.map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}</select>
      </div>

      <div className="grid grid-sidebar">
        <Card title="Available office hours" pad={false}>
          {slots.loading && <Loading />}
          {!slots.loading && visible.length === 0 && <Empty title="No office hours published">Course staff can add office-hour slots for each course.</Empty>}
          {visible.map((s: any) => (
            <div key={s.id} style={{ padding: "14px 16px", borderBottom: "1px solid var(--border)" }}>
              <div className="row-between">
                <div>
                  <span className="course-code">{s.course_code}</span> <b>{s.host_name}</b> {s.host_agent_slug && <Badge tone="pending">AI agent</Badge>}
                  <div className="small mono">{DAYS[s.day_of_week]} {s.start_time.slice(0, 5)}–{s.end_time.slice(0, 5)} · {s.mode === "online" ? "Online" : "In person"} · {s.location}</div>
                  {s.notes && <div className="small">{s.notes}</div>}
                </div>
                <button className="btn btn-primary btn-sm" disabled={s.bookings_count >= s.capacity} onClick={() => openBook(s)}>{s.bookings_count >= s.capacity ? "Fully booked" : "Book appointment"}</button>
              </div>
              <div className="small" style={{ marginTop: 4 }}>{s.capacity - s.bookings_count} of {s.capacity} places free</div>
            </div>
          ))}
        </Card>

        <Card title="My appointments" pad={false}>
          {myBookings.length === 0 && <Empty title="No appointments booked" />}
          {myBookings.map((b: any) => (
            <div key={b.id} style={{ padding: "10px 14px", borderBottom: "1px solid var(--border)" }}>
              <div className="row-between"><b className="small">{b.course_code} · {b.host_name}</b><Badge tone={b.status === "booked" ? "info" : b.status === "completed" ? "success" : "outline"}>{b.status}</Badge></div>
              <div className="small mono">{new Date(b.starts_at).toLocaleString()}</div>
              <div className="small">Topic: {b.topic}</div>
              {b.notes && <div className="small">{b.notes}</div>}
              {b.status === "booked" && <button className="btn btn-sm btn-danger" style={{ marginTop: 6 }} onClick={() => cancel(b)}>Cancel</button>}
            </div>
          ))}
        </Card>
      </div>

      {bookSlot && (
        <Modal title={`Book: ${bookSlot.course_code} — ${bookSlot.host_name}`} onClose={() => setBookSlot(null)} footer={<><button className="btn" onClick={() => setBookSlot(null)}>Cancel</button><button className="btn btn-primary" disabled={busy || !form.topic || !form.starts_at} onClick={book}>{busy ? "Booking…" : "Confirm booking"}</button></>}>
          <ErrorBox message={err} />
          <Notice tone="info">This slot repeats every {DAYS[bookSlot.day_of_week]} from {bookSlot.start_time.slice(0, 5)} to {bookSlot.end_time.slice(0, 5)}, {bookSlot.location}. Choose a start time inside that window.</Notice>
          <Field label="Start date and time"><input type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} /></Field>
          <Field label="Topic"><input type="text" value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })} placeholder="e.g. Recursion termination proof" /></Field>
          <Field label="Notes for the host (optional)"><textarea value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="What have you tried? Where are you stuck?" /></Field>
        </Modal>
      )}
    </div>
  );
}
