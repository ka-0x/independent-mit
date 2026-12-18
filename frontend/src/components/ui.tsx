import { useEffect, useState, type ReactNode } from "react";

export function PageHeader({ eyebrow, title, lede, actions }: { eyebrow?: string; title: string; lede?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {lede && <p className="lede">{lede}</p>}
      </div>
      {actions && <div className="page-head-actions">{actions}</div>}
    </div>
  );
}

export function Card({ title, actions, children, className = "", pad = true }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; pad?: boolean }) {
  return (
    <section className={`card ${className}`}>
      {title && (
        <div className="card-head">
          <h2>{title}</h2>
          {actions && <div className="row">{actions}</div>}
        </div>
      )}
      {pad ? <div className="card-body">{children}</div> : children}
    </section>
  );
}

export function Badge({ tone = "", children, title }: { tone?: string; children: ReactNode; title?: string }) {
  return <span className={`badge ${tone ? `badge-${tone}` : ""}`} title={title}>{children}</span>;
}

export function ProgressBar({ value, tone = "" }: { value: number; tone?: string }) {
  const pct = Math.max(0, Math.min(100, value || 0));
  return <div className={`progress ${tone ? `progress-${tone}` : ""}`} role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${pct}%` }} /></div>;
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="loading-block"><span className="spinner" aria-hidden="true" /> {label}</div>;
}

export function ErrorBox({ message, onRetry }: { message: string | null; onRetry?: () => void }) {
  if (!message) return null;
  return (
    <div className="alert alert-error" role="alert">
      <div>
        <strong>Something went wrong</strong>
        {message}
        {onRetry && <div style={{ marginTop: 6 }}><button className="btn btn-sm" onClick={onRetry}>Try again</button></div>}
      </div>
    </div>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "success" | "warning" | "error"; children: ReactNode }) {
  return <div className={`alert alert-${tone}`} role={tone === "error" ? "alert" : "status"}><div>{children}</div></div>;
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="empty"><strong>{title}</strong>{children}</div>;
}

export function Tabs({ tabs, active, onChange }: { tabs: { id: string; label: string }[]; active: string; onChange: (id: string) => void }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={active === t.id} className={active === t.id ? "active" : ""} onClick={() => onChange(t.id)}>{t.label}</button>
      ))}
    </div>
  );
}

export function Modal({ title, onClose, children, footer }: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="modal-scrim" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head"><h3>{title}</h3><button className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Close">✕</button></div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

export function Stat({ label, value, sub, plain = false }: { label: string; value: ReactNode; sub?: ReactNode; plain?: boolean }) {
  return (
    <div className={`stat ${plain ? "plain" : ""}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  );
}

/** Tiny, safe Markdown renderer (headings, bold, blockquotes, lists, code, links). No HTML injection. */
export function Markdown({ text }: { text: string }) {
  const lines = (text || "").split("\n");
  const out: ReactNode[] = [];
  let list: ReactNode[] = [];
  const flush = () => {
    if (list.length) { out.push(<ul key={`ul-${out.length}`}>{list}</ul>); list = []; }
  };
  const inline = (s: string, key: string) => {
    const parts: ReactNode[] = [];
    const regex = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
    let last = 0, m: RegExpExecArray | null, i = 0;
    while ((m = regex.exec(s))) {
      if (m.index > last) parts.push(s.slice(last, m.index));
      const tok = m[0];
      if (tok.startsWith("**")) parts.push(<strong key={`${key}-${i}`}>{tok.slice(2, -2)}</strong>);
      else if (tok.startsWith("`")) parts.push(<code key={`${key}-${i}`}>{tok.slice(1, -1)}</code>);
      else {
        const mm = /\[([^\]]+)\]\(([^)]+)\)/.exec(tok);
        if (mm && /^(https?:|\/)/.test(mm[2])) parts.push(<a key={`${key}-${i}`} href={mm[2]} target="_blank" rel="noreferrer">{mm[1]}</a>);
        else parts.push(tok);
      }
      last = m.index + tok.length; i++;
    }
    if (last < s.length) parts.push(s.slice(last));
    return parts;
  };
  lines.forEach((raw, idx) => {
    const line = raw.trimEnd();
    if (/^-\s+/.test(line) || /^\*\s+/.test(line)) { list.push(<li key={`li-${idx}`}>{inline(line.replace(/^[-*]\s+/, ""), `l${idx}`)}</li>); return; }
    flush();
    if (!line.trim()) return;
    if (line.startsWith("### ")) out.push(<h4 key={idx}>{inline(line.slice(4), `h${idx}`)}</h4>);
    else if (line.startsWith("## ")) out.push(<h3 key={idx}>{inline(line.slice(3), `h${idx}`)}</h3>);
    else if (line.startsWith("# ")) out.push(<h2 key={idx}>{inline(line.slice(2), `h${idx}`)}</h2>);
    else if (line.startsWith("> ")) out.push(<blockquote key={idx}>{inline(line.slice(2), `q${idx}`)}</blockquote>);
    else if (line.startsWith("```")) out.push(<pre key={idx}><code>{line.slice(3)}</code></pre>);
    else out.push(<p key={idx}>{inline(line, `p${idx}`)}</p>);
  });
  flush();
  return <div className="md">{out}</div>;
}

/** Simple confirm-less inline form helpers */
export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <div className="field"><label>{label}</label>{children}{hint && <span className="hint">{hint}</span>}</div>;
}

export function useToastMessage() {
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => {
    if (!msg) return;
    const t = setTimeout(() => setMsg(null), 5000);
    return () => clearTimeout(t);
  }, [msg]);
  return { msg, setMsg };
}
