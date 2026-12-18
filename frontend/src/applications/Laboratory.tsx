import { useEffect, useState } from "react";
import { useApi } from "../hooks/useApi";
import { api, results } from "../services/api";
import { Badge, Card, Empty, ErrorBox, Field, Loading, Notice, PageHeader } from "../components/ui";

const LANGS = [
  { id: "python", label: "Python" }, { id: "c", label: "C (C11)" }, { id: "cpp", label: "C++ (C++20)" }, { id: "riscv", label: "RISC-V assembly (simulation)" },
];

export default function Laboratory() {
  const exercises = useApi<any>("/lab-exercises/");
  const caps = useApi<any>("/lab/capabilities/");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [mode, setMode] = useState<"exercise" | "playground">("exercise");
  const [code, setCode] = useState("");
  const [stdin, setStdin] = useState("");
  const [lang, setLang] = useState("python");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const history = useApi<any>(selectedId ? `/lab-submissions/?exercise=${selectedId}` : null, [selectedId]);

  const list = results(exercises.data);
  const selected = list.find((e: any) => e.id === selectedId) || null;

  useEffect(() => {
    if (list.length && !selectedId) { setSelectedId(list[0].id); setCode(list[0].starter_code || ""); setLang(list[0].language); }
  }, [list.length]);

  const pick = (ex: any) => { setSelectedId(ex.id); setCode(ex.starter_code || ""); setLang(ex.language); setResult(null); setMode("exercise"); setErr(null); setMsg(null); };

  const run = async () => {
    setBusy(true); setErr(null); setResult(null); setMsg(null);
    try {
      if (mode === "exercise" && selected) {
        const res = await api.post(`/lab-exercises/${selected.id}/run/`, { code });
        setResult(res.submission);
        setMsg(res.submission.passed ? "All tests passed." : "Some tests did not pass. Read the diagnostics and try again.");
        history.reload();
      } else {
        const res = await api.post("/lab/run/", { language: lang, code, stdin, time_limit: 5 });
        setResult({ playground: true, ...res });
      }
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  const output = result?.results?.length ? result.results.map((r: any) => `[${r.passed ? "PASS" : "FAIL"}] ${r.name}${r.runtime_ms ? ` (${r.runtime_ms} ms)` : ""}\n${r.output || ""}${r.expected && !r.hidden ? `\n expected: ${r.expected}` : ""}`).join("\n\n") : "";

  return (
    <div>
      <PageHeader
        eyebrow="Application 09"
        title="Laboratory & Computing Platform"
        lede="Practical work with isolated code execution: Python, C and C++ run in a resource-limited sandbox. RISC-V runs in a simulation when the toolchain is installed."
        actions={<div className="row">{["python", "c", "cpp", "riscv"].map((l) => <Badge key={l} tone={caps.data?.languages?.[l] ? "success" : "warning"}>{l}: {caps.data?.languages?.[l] ? "available" : "not installed"}</Badge>)}<Badge tone="outline">backend: {caps.data?.execution_backend || "…"}</Badge></div>}
      />
      <Notice tone="info">
        <strong>Security boundary</strong>
        With no Docker installed, code runs in a restricted local subprocess: temporary directory, cleared environment, CPU, memory, file-size and process limits, hard timeout and output truncation. This stops resource abuse but is not a full security wall against hostile code. Install Docker to use the container backend (no network, read-only mounts, memory and CPU limits) — it is selected automatically when available.
      </Notice>
      <ErrorBox message={err} />

      <div className="lab-layout">
        <div className="stack">
          <Card title="Laboratory exercises" pad={false}>
            <button className={`exercise-item ${mode === "playground" ? "active" : ""}`} onClick={() => { setMode("playground"); setResult(null); setErr(null); setMsg(null); }}>
              <b>Playground</b><small>Run your own code in any available language.</small>
            </button>
            {exercises.loading && <Loading />}
            {list.map((ex: any) => (
              <button key={ex.id} className={`exercise-item ${mode === "exercise" && selectedId === ex.id ? "active" : ""}`} onClick={() => pick(ex)}>
                <b>{ex.title}</b><small>{ex.course_code} · {ex.language} · {ex.kind_label}</small>
              </button>
            ))}
            {!exercises.loading && list.length === 0 && <Empty title="No laboratory exercises" />}
          </Card>

          {mode === "exercise" && selected && (
            <Card title="Attempt history" pad={false}>
              {(history.data?.results || []).length === 0 && <div className="empty">No attempts yet.</div>}
              {(history.data?.results || []).slice(0, 8).map((s: any) => (
                <div key={s.id} className="row-between" style={{ padding: "8px 12px", borderBottom: "1px solid var(--border)", fontSize: "var(--text-xs)" }}>
                  <span className="mono">{new Date(s.created_at).toLocaleString()}</span>
                  <Badge tone={s.passed ? "success" : "error"}>{s.tests_total ? `${s.tests_passed}/${s.tests_total}` : s.passed ? "ok" : "failed"}</Badge>
                </div>
              ))}
            </Card>
          )}
        </div>

        <div className="stack">
          {mode === "exercise" && selected && (
            <Card title={selected.title} actions={<Badge tone="outline">{selected.course_code}</Badge>}>
              <p>{selected.description}</p>
              {selected.instructions && <p style={{ whiteSpace: "pre-wrap" }}>{selected.instructions}</p>}
              {selected.hardware_note && <Notice tone="warning"><strong>Simulation note</strong>{selected.hardware_note}</Notice>}
              {selected.test_cases?.length > 0 && (
                <div className="small" style={{ marginBottom: 10 }}>
                  <b>Sample tests:</b> {selected.test_cases.map((t: any, i: number) => <span key={i} className="mono" style={{ marginRight: 8 }}>{t.name}{t.stdin ? ` (stdin: ${JSON.stringify(t.stdin.trim())})` : ""}</span>)}
                  <span>· hidden tests exist and are not shown.</span>
                </div>
              )}
            </Card>
          )}

          <div className="lab-shell">
            <div className="lab-bar">
              <span>independent-mit laboratory · {mode === "playground" ? lang : selected?.language || "python"} · sandbox</span>
              <span>{caps.data?.execution_enabled === false ? "EXECUTION DISABLED" : "READY"}</span>
            </div>
            {mode === "playground" && (
              <div className="form-row" style={{ marginBottom: 10 }}>
                <Field label="Language"><select value={lang} onChange={(e) => setLang(e.target.value)} style={{ background: "#0e1620", color: "#dbe7f2", borderColor: "#34495e" }}>{LANGS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}</select></Field>
                <Field label="Standard input (stdin)"><input type="text" value={stdin} onChange={(e) => setStdin(e.target.value)} placeholder="input passed to the program" style={{ background: "#0e1620", color: "#dbe7f2", borderColor: "#34495e" }} /></Field>
              </div>
            )}
            <textarea value={code} onChange={(e) => setCode(e.target.value)} spellCheck={false} aria-label="Source code" placeholder="Write your code here…" />
            <div className="row" style={{ marginTop: 10 }}>
              <button className="btn btn-primary" disabled={busy || !code.trim()} onClick={run}>{busy ? "Running in sandbox…" : mode === "exercise" ? "Run tests" : "Run code"}</button>
              {mode === "exercise" && selected && <button className="btn" style={{ background: "transparent", color: "#cfe0ee", borderColor: "#41586e" }} onClick={() => { setCode(selected.starter_code || ""); setResult(null); }}>Reset to starter code</button>}
              <span className="small" style={{ color: "#8fa5ba" }}>Limits: 5 s CPU · 256 MB memory · no shell · output truncated at 20 000 characters</span>
            </div>
            {msg && <div style={{ marginTop: 10 }}><Notice tone={result?.passed ? "success" : "warning"}>{msg}</Notice></div>}
            {result && (result.playground ? (
              <div className="lab-output">
                {`exit code: ${result.exit_code} · ${result.runtime_ms} ms · backend: ${result.backend || "—"}${result.timed_out ? " · TIMED OUT" : ""}\n\n`}
                {result.stdout || ""}{result.stderr || ""}{result.error || ""}
              </div>
            ) : (
              <>
                {result.compile_output && <div className="lab-output">{result.compile_output}</div>}
                <div className="lab-output">{output || "No test cases for this exercise — run result is shown in the history."}</div>
              </>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
