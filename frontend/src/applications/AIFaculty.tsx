import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Loading, Markdown, Notice, PageHeader } from "../components/ui";

export default function AIFaculty() {
  const [params] = useSearchParams();
  const agents = useApi<any>("/ai/agents/");
  const status = useApi<any>("/ai/status/");
  const courses = useApi<any>("/courses/?ordering=code");
  const sessions = useApi<any>("/ai/sessions/");
  const [agentSlug, setAgentSlug] = useState("professor");
  const [courseId, setCourseId] = useState<string>(params.get("course") || "");
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const logRef = useRef<HTMLDivElement>(null);

  const agentList = results(agents.data);
  const agent = agentList.find((a: any) => a.slug === agentSlug);
  const sessionList = results(sessions.data);

  useEffect(() => { if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight; }, [messages]);

  const newSession = () => { setSessionId(null); setMessages([]); setErr(null); };

  const openSession = async (s: any) => {
    setSessionId(s.id); setAgentSlug(s.agent_slug); setCourseId(s.course ? String(s.course) : ""); setErr(null);
    try { const detail = await api.get(`/ai/sessions/${s.id}/`); setMessages(detail.messages || []); } catch (e: any) { setErr(e.message); }
  };

  const send = async () => {
    const text = input.trim();
    if (!text) return;
    setBusy(true); setErr(null);
    const optimistic = [...messages, { id: `tmp-${Date.now()}`, role: "user", content: text, created_at: new Date().toISOString() }];
    setMessages(optimistic); setInput("");
    try {
      if (sessionId) {
        const res = await api.post(`/ai/sessions/${sessionId}/messages/`, { content: text });
        setMessages(res.messages);
      } else {
        const res = await api.post("/ai/ask/", { agent: agentSlug, course: courseId ? Number(courseId) : null, message: text });
        setSessionId(res.session.id); setMessages(res.session.messages || [...optimistic, res.reply]);
      }
      sessions.reload();
    } catch (e: any) { setErr(e.message); setMessages(messages); } finally { setBusy(false); }
  };

  const deleteSession = async (s: any) => {
    if (!window.confirm("Delete this conversation?")) return;
    await api.del(`/ai/sessions/${s.id}/`);
    if (sessionId === s.id) newSession();
    sessions.reload();
  };

  return (
    <div>
      <PageHeader
        eyebrow="Application 08 — AI Faculty"
        title="AI Faculty & Academic Support"
        lede="Six specialised academic agents. They answer from the course knowledge base, cite their sources, and never invent official MIT policies, official grades or faculty feedback."
        actions={<Badge tone={status.data?.configured ? "success" : "warning"}>{status.data?.configured ? `External model: ${status.data.model}` : "Offline knowledge-base mode"}</Badge>}
      />
      {status.data && !status.data.configured && (
        <Notice tone="info">
          <strong>No external AI model is configured</strong>
          Every non-AI feature works normally. Agents run in offline knowledge-base mode: they retrieve the most relevant course sources, cite them, and give role-specific study guidance, but they cannot generate full explanations. To enable full answers, set <code>AI_PROVIDER=openai_compatible</code>, <code>AI_API_KEY</code>, <code>AI_BASE_URL</code> and <code>AI_MODEL</code> in <code>.env</code> (any OpenAI-compatible endpoint, including local Ollama or LM Studio). Replies then come from that model, grounded in the same sources and marked external-model.
        </Notice>
      )}
      <ErrorBox message={err || agents.error} />

      <div className="agent-grid" style={{ marginBottom: 18 }}>
        {agentList.map((a: any) => (
          <button key={a.slug} className={`agent-card ${agentSlug === a.slug ? "active" : ""}`} onClick={() => { setAgentSlug(a.slug); newSession(); }}>
            <span className="role">{a.title}</span>
            <b>{a.name}</b>
            <p>{a.description}</p>
            <div style={{ marginTop: 8 }}>{a.capabilities.slice(0, 3).map((c: string) => <Badge key={c} tone="outline">{c.replace(/_/g, " ")}</Badge>)}</div>
          </button>
        ))}
      </div>

      <div className="grid grid-sidebar">
        <Card title={sessionId ? `${agent?.name || "Agent"} — conversation` : `${agent?.name || "Agent"} — new conversation`} actions={
          <>
            <select value={courseId} onChange={(e) => { setCourseId(e.target.value); if (sessionId) newSession(); }} style={{ width: "auto" }} aria-label="Course context">
              <option value="">No course context</option>
              {results(courses.data).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
            </select>
            {sessionId && <button className="btn btn-sm" onClick={newSession}>New conversation</button>}
          </>
        }>
          <div className="chat-log" ref={logRef}>
            {messages.length === 0 && (
              <div className="empty" style={{ width: "100%" }}>
                <strong>{agent?.title} is ready</strong>
                {agentSlug === "professor" && "Ask about a concept, a lecture or the syllabus. Example: “How do I prove that a recursive function terminates?”"}
                {agentSlug === "teaching_assistant" && "Ask for a hint, not a full solution. Example: “Give me a hint for the recursion part of Problem Set 1.”"}
                {agentSlug === "grader" && "Ask how a rubric criterion is applied. To grade work, use the grading report (staff) — grades are recorded there."}
                {agentSlug === "lab_instructor" && "Ask about laboratory procedures, debugging strategy or code review."}
                {agentSlug === "academic_advisor" && "Ask about your degree progress, prerequisite gaps or next semester."}
                {agentSlug === "exam_officer" && "Ask about examination rules, timing or your recorded attempts."}
              </div>
            )}
            {messages.map((m: any) => (
              <div key={m.id} className={`msg ${m.role === "user" ? "user" : ""}`}>
                <div className="msg-meta">{m.role === "user" ? "You" : `${agent?.title || "Agent"} · ${m.mode === "external-model" ? `external model (${m.model_used})` : "offline knowledge base"}`}{m.created_at ? ` · ${new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : ""}</div>
                <Markdown text={m.content} />
                {m.citations?.length > 0 && (
                  <div className="citations">
                    <b>Sources cited</b>
                    {m.citations.map((c: any) => <span className="citation-chip" key={c.index} title={c.reference}>[{c.index}] {c.title}</span>)}
                  </div>
                )}
              </div>
            ))}
            {busy && <div className="msg"><div className="msg-meta">{agent?.title}</div><span className="spinner" /> Thinking…</div>}
          </div>
          <div className="row" style={{ alignItems: "flex-end" }}>
            <textarea style={{ flex: 1, minHeight: 64 }} value={input} onChange={(e) => setInput(e.target.value)} placeholder={`Message the ${agent?.title || "agent"}… (Ctrl+Enter to send)`} onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) send(); }} aria-label="Message" />
            <button className="btn btn-primary" disabled={busy || !input.trim()} onClick={send}>Send</button>
          </div>
          <p className="small" style={{ marginTop: 8, marginBottom: 0 }}>Session history is saved to your account. Replies are academic support, not official MIT statements or grades.</p>
        </Card>

        <Card title="Conversation history" pad={false}>
          {sessions.loading && <Loading />}
          {!sessions.loading && sessionList.length === 0 && <Empty title="No conversations yet" />}
          {sessionList.map((s: any) => (
            <div key={s.id} className={`exercise-item ${sessionId === s.id ? "active" : ""}`} onClick={() => openSession(s)} role="button" tabIndex={0}>
              <div className="row-between"><b>{s.title}</b>{sessionId === s.id ? <span className="small">{new Date(s.updated_at).toLocaleDateString()}</span> : null}</div>
              <small>{s.agent_name} {s.course_code ? `· ${s.course_code}` : ""} · {s.messages?.length ?? ""} messages</small>
              <div style={{ marginTop: 4 }}><button className="link-btn small" onClick={(e) => { e.stopPropagation(); deleteSession(s); }}>Delete</button></div>
            </div>
          ))}
        </Card>
      </div>
    </div>
  );
}
