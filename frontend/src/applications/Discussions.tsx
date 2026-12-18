import { useState } from "react";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Markdown, Modal, Notice, PageHeader } from "../components/ui";

const CATS = ["question", "lecture", "reading", "assignment", "lab", "general"];

export default function Discussions() {
  const { user, isStaff } = useAuth();
  const courses = useApi<any>("/courses/?ordering=code");
  const [filters, setFilters] = useState({ course: "", category: "", search: "" });
  const qs = new URLSearchParams();
  if (filters.course) qs.set("course", filters.course);
  if (filters.category) qs.set("category", filters.category);
  if (filters.search) qs.set("search", filters.search);
  const threads = useApi<any>(`/discussion-threads/?${qs.toString()}`, [qs.toString()]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const thread = useApi<any>(activeId ? `/discussion-threads/${activeId}/` : null, [activeId]);
  const [newOpen, setNewOpen] = useState(false);
  const [form, setForm] = useState({ course: "", title: "", body: "", category: "question", linked_item: "" });
  const [reply, setReply] = useState("");
  const [askAgent, setAskAgent] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const list = results(threads.data);
  const t = thread.data;
  const courseList = results(courses.data);

  const createThread = async () => {
    setBusy(true); setErr(null);
    try {
      const created = await api.post("/discussion-threads/", { course: Number(form.course), title: form.title, body: form.body, category: form.category, linked_item: form.linked_item });
      setNewOpen(false); setForm({ course: "", title: "", body: "", category: "question", linked_item: "" });
      threads.reload(); setActiveId(created.id);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const postReply = async () => {
    if (!reply.trim() || !t) return;
    setBusy(true); setErr(null); setMsg(null);
    try {
      const payload: any = { body: reply.trim() };
      if (askAgent) payload.ask_agent = askAgent;
      await api.post(`/discussion-threads/${t.id}/messages/`, payload);
      setReply(""); thread.reload(); threads.reload();
      if (askAgent) setMsg("Your message was posted and the AI agent answered.");
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const accept = async (m: any) => { setErr(null); try { await api.post(`/discussion-messages/${m.id}/accept/`); thread.reload(); threads.reload(); } catch (e: any) { setErr(e.message); } };
  const setStatus = async (status: string) => { await api.post(`/discussion-threads/${t.id}/resolve/`, { status }); thread.reload(); threads.reload(); };
  const deleteThread = async (th: any) => { if (!window.confirm(`Delete thread "${th.title}"?`)) return; await api.del(`/discussion-threads/${th.id}/`); if (activeId === th.id) setActiveId(null); threads.reload(); };

  return (
    <div>
      <PageHeader
        eyebrow="Application 11 — Discussions & Office Hours"
        title="Course Discussions"
        lede="Ask questions by course, lecture, reading or assignment. Ask a Teaching Assistant or Professor agent for help, accept the best explanation, and keep the conversation history."
        actions={<button className="btn btn-primary" onClick={() => { setNewOpen(true); setErr(null); }}>+ New question</button>}
      />
      <ErrorBox message={err || threads.error} />
      {msg && <Notice tone="success">{msg}</Notice>}

      <div className="filter-bar">
        <input type="search" placeholder="Search questions…" value={filters.search} onChange={(e) => setFilters({ ...filters, search: e.target.value })} aria-label="Search threads" />
        <select value={filters.course} onChange={(e) => setFilters({ ...filters, course: e.target.value })} aria-label="Filter by course"><option value="">All courses</option>{courseList.map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}</select>
        <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })} aria-label="Filter by category"><option value="">All categories</option>{CATS.map((c) => <option key={c} value={c}>{c}</option>)}</select>
      </div>

      <div className="grid grid-sidebar">
        <Card title={`Threads (${list.length})`} pad={false}>
          {threads.loading && <Loading />}
          {!threads.loading && list.length === 0 && <Empty title="No discussions yet">Start a question, or answer one.</Empty>}
          {list.map((th: any) => (
            <div key={th.id} className={`exercise-item ${activeId === th.id ? "active" : ""}`} onClick={() => { setActiveId(th.id); setErr(null); setMsg(null); }} role="button" tabIndex={0}>
              <div className="row-between"><div className="row" style={{ gap: 6 }}><Badge tone={th.status === "resolved" ? "success" : th.status === "answered" ? "info" : "outline"}>{th.status}</Badge><span className="course-code">{th.course_code}</span><Badge tone="outline">{th.category}</Badge></div><span className="small">{th.reply_count} replies · {th.views} views</span></div>
              <b style={{ display: "block", marginTop: 4 }}>{th.title}</b>
              <small>{th.author_name} · {new Date(th.updated_at).toLocaleDateString()}{th.linked_item ? ` · on: ${th.linked_item}` : ""}</small>
            </div>
          ))}
        </Card>

        <div className="stack">
          {!t && <Card><Empty title="Select a thread">Choose a question on the left, or create a new one.</Empty></Card>}
          {thread.loading && !t && <Loading />}
          {t && activeId && (
            <>
              <Card title={t.title} actions={<><Badge tone={t.status === "resolved" ? "success" : t.status === "answered" ? "info" : "outline"}>{t.status}</Badge>{(t.author === user?.id || isStaff) && <button className="btn btn-sm btn-danger" onClick={() => deleteThread(t)}>Delete</button>}</>}>
                <div className="small" style={{ marginBottom: 8 }}><span className="course-code">{t.course_code}</span> · {t.author_name} · {new Date(t.created_at).toLocaleString()} · category: {t.category}{t.linked_item ? ` · about: ${t.linked_item}` : ""}</div>
                <p style={{ whiteSpace: "pre-wrap" }}>{t.body}</p>
                {(t.author === user?.id || isStaff) && (
                  <div className="row">
                    <span className="small">Mark as:</span>
                    {["open", "answered", "resolved"].map((st) => <button key={st} className={`btn btn-sm ${t.status === st ? "btn-dark" : ""}`} onClick={() => setStatus(st)}>{st}</button>)}
                  </div>
                )}
              </Card>

              <Card title={`Replies (${t.messages?.length || 0})`}>
                {(t.messages || []).map((m: any) => (
                  <div key={m.id} style={{ padding: "10px 0", borderBottom: "1px solid var(--border)" }}>
                    <div className="row-between">
                      <div className="row" style={{ gap: 6 }}>
                        <b className="small">{m.author_name}</b>
                        {m.is_ai_generated && <Badge tone="pending">AI · {m.author_agent_slug?.replace("_", " ")}</Badge>}
                        {m.is_accepted && <Badge tone="success">Accepted answer</Badge>}
                        <span className="small">{new Date(m.created_at).toLocaleString()}</span>
                      </div>
                      {(t.author === user?.id || isStaff) && !m.is_accepted && <button className="btn btn-sm" onClick={() => accept(m)}>Accept explanation</button>}
                    </div>
                    <div style={{ marginTop: 6 }}><Markdown text={m.body} /></div>
                    {m.citations?.length > 0 && <div className="citations"><b>Sources cited</b>{m.citations.map((c: any) => <span key={c.index} className="citation-chip" title={c.reference}>[{c.index}] {c.title}</span>)}</div>}
                  </div>
                ))}
                <div style={{ marginTop: 14 }}>
                  <Field label="Your reply"><textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Write a thoughtful reply…" /></Field>
                  <div className="row">
                    <select value={askAgent} onChange={(e) => setAskAgent(e.target.value)} style={{ width: "auto" }} aria-label="Ask an AI agent">
                      <option value="">No AI agent</option>
                      <option value="teaching_assistant">Also ask the Teaching Assistant Agent</option>
                      <option value="professor">Also ask the Course Professor Agent</option>
                      <option value="lab_instructor">Also ask the Laboratory Instructor Agent</option>
                    </select>
                    <button className="btn btn-primary" disabled={busy || !reply.trim()} onClick={postReply}>{busy ? "Posting…" : "Post reply"}</button>
                  </div>
                  <p className="small" style={{ marginTop: 8, marginBottom: 0 }}>An AI agent reply is labelled AI-generated and cites course sources. It is study support, not an official answer key.</p>
                </div>
              </Card>
            </>
          )}
        </div>
      </div>

      {newOpen && (
        <Modal title="New discussion question" onClose={() => setNewOpen(false)} footer={<><button className="btn" onClick={() => setNewOpen(false)}>Cancel</button><button className="btn btn-primary" disabled={busy || !form.course || !form.title || !form.body} onClick={createThread}>{busy ? "Posting…" : "Post question"}</button></>}>
          <div className="form-row">
            <Field label="Course"><select value={form.course} onChange={(e) => setForm({ ...form, course: e.target.value })}><option value="">Choose a course…</option>{courseList.map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}</select></Field>
            <Field label="Category"><select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>{CATS.map((c) => <option key={c} value={c}>{c}</option>)}</select></Field>
          </div>
          <Field label="Title"><input type="text" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Short, specific question title" /></Field>
          <Field label="Question"><textarea value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} placeholder="Explain what you tried and where you are stuck." /></Field>
          <Field label="Related lecture, reading or assignment (optional)" hint="Example: Lecture 2 — Recursion, or Problem Set 1"><input type="text" value={form.linked_item} onChange={(e) => setForm({ ...form, linked_item: e.target.value })} /></Field>
        </Modal>
      )}
    </div>
  );
}
