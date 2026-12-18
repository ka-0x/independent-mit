import { useEffect, useState } from "react";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { api, results } from "../services/api";
import { Badge, Card, ErrorBox, Field, Loading, Notice, PageHeader } from "../components/ui";

export default function Settings() {
  const { user, profile, refresh, theme, setTheme, logout } = useAuth();
  const programmes = useApi<any>("/programmes/");
  const terms = useApi<any>("/terms/");
  const caps = useApi<any>("/lab/capabilities/");
  const [form, setForm] = useState({ programme: "", entry_term: "", bio: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (profile) setForm({ programme: profile.programme ? String(profile.programme) : "", entry_term: profile.entry_term ? String(profile.entry_term) : "", bio: profile.bio || "" });
  }, [profile]);

  const save = async () => {
    setBusy(true); setErr(null); setMsg(null);
    try {
      await api.patch("/profile/me/", { programme: form.programme ? Number(form.programme) : null, entry_term: form.entry_term ? Number(form.entry_term) : null, bio: form.bio });
      await refresh(); setMsg("Profile saved.");
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  return (
    <div>
      <PageHeader eyebrow="Account" title="Settings" lede="Your student profile, programme selection, appearance and system information." />
      <ErrorBox message={err} />
      {msg && <Notice tone="success">{msg}</Notice>}

      <div className="grid grid-sidebar">
        <div className="stack">
          <Card title="Student profile">
            {!profile && <Loading />}
            {profile && (
              <>
                <dl className="kv" style={{ marginBottom: 14 }}>
                  <dt>Username</dt><dd className="mono">{user?.username}</dd>
                  <dt>Student number</dt><dd className="mono">{profile.student_number}</dd>
                  <dt>Roles</dt><dd>{profile.roles.map((r: string) => <Badge key={r} tone="outline">{r.replace("_", " ")}</Badge>)}</dd>
                </dl>
                <Field label="Academic programme" hint="Used by the Degree Audit and Academic Advisor agent.">
                  <select value={form.programme} onChange={(e) => setForm({ ...form, programme: e.target.value })}>
                    <option value="">No programme selected</option>
                    {results(programmes.data).map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
                  </select>
                </Field>
                <Field label="Entry term">
                  <select value={form.entry_term} onChange={(e) => setForm({ ...form, entry_term: e.target.value })}>
                    <option value="">Not set</option>
                    {results(terms.data).map((t: any) => <option key={t.id} value={t.id}>{t.name} ({t.code})</option>)}
                  </select>
                </Field>
                <Field label="About me (optional)"><textarea value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} placeholder="Your background, goals, study preferences…" /></Field>
                <button className="btn btn-primary" disabled={busy} onClick={save}>{busy ? "Saving…" : "Save profile"}</button>
              </>
            )}
          </Card>

          <Card title="Appearance">
            <p className="small">Light theme is the primary institutional experience. The dark theme keeps the same identity.</p>
            <div className="row">
              <button className={`btn ${theme === "light" ? "btn-primary" : ""}`} onClick={() => setTheme("light")}>Light</button>
              <button className={`btn ${theme === "dark" ? "btn-primary" : ""}`} onClick={() => setTheme("dark")}>Dark</button>
            </div>
          </Card>
        </div>

        <div className="stack">
          <Card title="System information">
            {caps.loading && <Loading />}
            {caps.data && (
              <dl className="kv">
                <dt>AI provider</dt><dd>{caps.data.ai?.configured ? `External model: ${caps.data.ai.model}` : "Offline knowledge-base mode"}</dd>
                <dt>AI provider name</dt><dd className="mono">{caps.data.ai?.provider}</dd>
                <dt>Code sandbox</dt><dd className="mono">{caps.data.execution_backend}</dd>
                <dt>Code execution</dt><dd>{caps.data.execution_enabled ? "Enabled" : "Disabled"}</dd>
                <dt>Python</dt><dd>{caps.data.languages?.python ? "Available" : "Unavailable"}</dd>
                <dt>C compiler</dt><dd>{caps.data.languages?.c ? "Available" : "Not installed"}</dd>
                <dt>C++ compiler</dt><dd>{caps.data.languages?.cpp ? "Available" : "Not installed"}</dd>
                <dt>RISC-V toolchain</dt><dd>{caps.data.languages?.riscv ? "Available" : "Not installed (simulation labs report this)"}</dd>
              </dl>
            )}
          </Card>
          <Card title="Session">
            <p className="small">Sign out at the end of your session. Your data stays in the local academic database.</p>
            <button className="btn btn-danger" onClick={logout}>Sign out</button>
          </Card>
        </div>
      </div>
    </div>
  );
}
