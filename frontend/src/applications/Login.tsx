import { useState } from "react";
import { useAuth } from "../hooks/useAuth";
import { ErrorBox, Field, Notice } from "../components/ui";

// Production builds set VITE_ALLOW_REGISTRATION=false; local development keeps registration.
const allowRegistration = (import.meta as any).env?.VITE_ALLOW_REGISTRATION !== "false";

export default function Login() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [form, setForm] = useState({ username: "", password: "", password_confirm: "", email: "", display_name: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const set = (k: string) => (e: any) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login" || !allowRegistration) await login(form.username, form.password);
      else await register(form);
    } catch (err: any) {
      setError(err.message || "Could not sign in");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-wrap">
      <div className="login-brand">
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span className="imit-mark" aria-hidden="true"><span /><span /><span /><span /></span>
            <div className="imit-wordmark"><b style={{ color: "#fff" }}>Independent MIT</b><span>Digital Campus</span></div>
          </div>
          <h1>A university environment for rigorous independent study.</h1>
          <p>Plan your programme, study course material, submit assessments, work in the laboratory, and track mastery — all in one integrated academic system.</p>
          <p className="motto">Mens et Manus — Mind and Hand</p>
        </div>
        <p style={{ fontSize: "0.78rem", color: "#9fb0c0" }}>Independent educational platform. Not an official MIT product. No MIT degree or official MIT grades are awarded.</p>
      </div>

      <div className="login-form-side">
        <div className="login-card">
          <div className="eyebrow" style={{ color: "var(--imit-cardinal)", fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", fontSize: "0.72rem" }}>Student Portal</div>
          <h2 style={{ fontFamily: "var(--font-serif)", marginTop: 6 }}>{mode === "login" ? "Sign in to the campus" : "Create your student account"}</h2>
          <p className="small" style={{ marginBottom: 18 }}>
            {mode === "login" ? "Use your Independent MIT account." : "New accounts receive the Student role. Staff roles are assigned by an administrator."}
          </p>
          <ErrorBox message={error} />
          <form onSubmit={submit}>
            <Field label="Username"><input type="text" value={form.username} onChange={set("username")} autoComplete="username" required /></Field>
            {mode === "register" && allowRegistration && (
              <>
                <Field label="Display name"><input type="text" value={form.display_name} onChange={set("display_name")} required /></Field>
                <Field label="Email"><input type="email" value={form.email} onChange={set("email")} /></Field>
              </>
            )}
            <Field label="Password"><input type="password" value={form.password} onChange={set("password")} autoComplete={mode === "login" ? "current-password" : "new-password"} required /></Field>
            {mode === "register" && allowRegistration && (
              <Field label="Confirm password" hint="At least 8 characters, not entirely numeric."><input type="password" value={form.password_confirm} onChange={set("password_confirm")} required /></Field>
            )}
            <button className="btn btn-primary" style={{ width: "100%", padding: "10px 14px", marginTop: 6 }} disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}</button>
          </form>
          <div style={{ marginTop: 16, textAlign: "center" }} className="small">
            {!allowRegistration ? (
              <>Need an account? Ask your administrator to create one.</>
            ) : mode === "login" ? (
              <>No account yet? <button className="link-btn" onClick={() => { setMode("register"); setError(null); }}>Register as a student</button></>
            ) : (
              <>Already registered? <button className="link-btn" onClick={() => { setMode("login"); setError(null); }}>Sign in</button></>
            )}
          </div>
          {mode === "login" && allowRegistration && (
            <div style={{ marginTop: 20 }}>
              <Notice tone="info">
                <strong>Demo accounts (after seeding)</strong>
                Student: <code>student</code> / <code>StudentPass123!</code><br />
                Administrator: <code>admin</code> / <code>AdminPass123!</code><br />
                Academic staff: <code>faculty</code> / <code>FacultyPass123!</code>
              </Notice>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
