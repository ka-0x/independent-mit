import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { api } from "../services/api";
import { Empty } from "../components/ui";

type NavItem = { to: string; label: string; icon: string; end?: boolean };
type NavGroup = { label: string; items: NavItem[] };

const NAV: NavGroup[] = [
  { label: "Home", items: [{ to: "/", label: "Dashboard", icon: "⌂", end: true }] },
  {
    label: "Academics",
    items: [
      { to: "/catalog", label: "Course Catalog", icon: "▤" },
      { to: "/degree-audit", label: "Degree Audit", icon: "◈" },
      { to: "/planner", label: "Academic Planner", icon: "▦" },
      { to: "/class-planner", label: "Class Planner", icon: "◷" },
    ],
  },
  {
    label: "Learning",
    items: [
      { to: "/courses", label: "My Courses", icon: "▣" },
      { to: "/lectures", label: "Lectures", icon: "▶" },
      { to: "/readings", label: "Readings", icon: "▭" },
      { to: "/laboratory", label: "Laboratories", icon: "⚙" },
    ],
  },
  {
    label: "Assessment",
    items: [
      { to: "/assignments", label: "Assignments", icon: "✎" },
      { to: "/examinations", label: "Examinations", icon: "⏱" },
      { to: "/submissions", label: "Submissions", icon: "⇪" },
      { to: "/grades", label: "Grades", icon: "✓" },
      { to: "/feedback", label: "Feedback", icon: "✦" },
    ],
  },
  {
    label: "Faculty & Community",
    items: [
      { to: "/ai-faculty", label: "AI Faculty", icon: "◉" },
      { to: "/office-hours", label: "Office Hours", icon: "◫" },
      { to: "/discussions", label: "Discussions", icon: "❝" },
    ],
  },
  {
    label: "Academic Records",
    items: [
      { to: "/transcript", label: "Transcript", icon: "❧" },
      { to: "/degree-audit", label: "Degree Progress", icon: "◔" },
      { to: "/analytics", label: "Performance Analytics", icon: "◔" },
    ],
  },
  { label: "Calendar", items: [{ to: "/calendar", label: "Academic Calendar", icon: "▧" }] },
];

export function Brand() {
  return (
    <>
      <span className="imit-mark" aria-hidden="true"><span /><span /><span /><span /></span>
      <span className="imit-wordmark"><b>Independent MIT</b><span>Digital Campus</span></span>
    </>
  );
}

export default function Layout() {
  const { user, logout, theme, setTheme, isAdmin } = useAuth();
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setOpen(false);
    setShowNotifs(false);
  }, [location.pathname]);

  const loadNotifs = async () => {
    try {
      const data = await api.get("/notifications/");
      setNotifications(Array.isArray(data) ? data : data.results || []);
    } catch { /* ignore */ }
  };

  useEffect(() => {
    loadNotifs();
    const t = setInterval(loadNotifs, 60000);
    return () => clearInterval(t);
  }, []);

  const unread = notifications.filter((n) => !n.read).length;

  const markAll = async () => {
    await api.post("/notifications/mark_all_read/", {});
    loadNotifs();
  };
  const markOne = async (id: number) => {
    await api.post(`/notifications/${id}/mark_read/`, {});
    loadNotifs();
  };

  const currentLabel = (() => {
    const path = location.pathname;
    const all = NAV.flatMap((g) => g.items);
    const hit = all.filter((i) => (i.to !== "/" && path.startsWith(i.to))).sort((a, b) => b.to.length - a.to.length)[0];
    return hit?.label || "Dashboard";
  })();

  return (
    <div className="imit-app">
      {open && <div className="imit-scrim" onClick={() => setOpen(false)} />}
      <aside className={`imit-sidebar ${open ? "open" : ""}`} aria-label="Campus navigation">
        <Link to="/" className="imit-brand"><Brand /></Link>
        <nav className="imit-nav">
          {NAV.map((group) => (
            <div className="imit-nav-group" key={group.label}>
              <div className="imit-nav-label">{group.label}</div>
              {group.items.map((item) => (
                <NavLink key={item.to + item.label} to={item.to} end={item.end} className={({ isActive }) => (isActive ? "active" : "")}>
                  <span className="imit-nav-ico" aria-hidden="true">{item.icon}</span>{item.label}
                </NavLink>
              ))}
            </div>
          ))}
          {isAdmin && (
            <div className="imit-nav-group">
              <div className="imit-nav-label">Administration</div>
              <NavLink to="/admin" className={({ isActive }) => (isActive ? "active" : "")}><span className="imit-nav-ico" aria-hidden="true">⚙</span>Admin Dashboard</NavLink>
            </div>
          )}
          <div className="imit-nav-group">
            <div className="imit-nav-label">Account</div>
            <NavLink to="/settings" className={({ isActive }) => (isActive ? "active" : "")}><span className="imit-nav-ico" aria-hidden="true">◎</span>Settings</NavLink>
          </div>
        </nav>
      </aside>

      <div className="imit-main">
        <header className="imit-topbar">
          <div className="imit-topbar-left">
            <button className="btn btn-ghost btn-icon imit-menu-btn" onClick={() => setOpen((v) => !v)} aria-label="Toggle navigation">☰</button>
            <div className="imit-breadcrumb">Independent MIT / <b>{currentLabel}</b></div>
          </div>
          <div className="imit-topbar-right">
            <div style={{ position: "relative" }}>
              <button className="btn btn-ghost btn-sm" onClick={() => { setShowNotifs((v) => !v); loadNotifs(); }} aria-label={`Notifications (${unread} unread)`} aria-expanded={showNotifs}>
                Notifications {unread > 0 && <span className="badge badge-red">{unread}</span>}
              </button>
              {showNotifs && (
                <div className="card" style={{ position: "absolute", right: 0, top: 38, width: 340, maxWidth: "86vw", zIndex: 50, boxShadow: "var(--shadow-lg)" }}>
                  <div className="card-head"><h3>Notifications</h3>{unread > 0 && <button className="btn btn-sm btn-ghost" onClick={markAll}>Mark all read</button>}</div>
                  <div style={{ maxHeight: 360, overflowY: "auto" }}>
                    {notifications.length === 0 && <Empty title="No notifications yet" />}
                    {notifications.map((n) => (
                      <button key={n.id} className="exercise-item" style={{ opacity: n.read ? 0.65 : 1 }} onClick={() => { markOne(n.id); if (n.link) window.location.hash = ""; }}>
                        <b>{n.title}</b>
                        <small>{n.body}</small>
                        <small className="mono">{new Date(n.created_at).toLocaleString()}</small>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => setTheme(theme === "light" ? "dark" : "light")} aria-label="Toggle colour theme" title="Toggle light/dark theme">{theme === "light" ? "◐ Dark" : "◑ Light"}</button>
            <span className="small imit-hide-sm">{user?.display_name || user?.username}</span>
            <button className="btn btn-sm" onClick={logout}>Sign out</button>
          </div>
        </header>

        <main className="imit-content">
          <Outlet />
        </main>
        <footer className="imit-footer">
          Independent MIT is an independent educational platform. It is not an official MIT product and does not award MIT degrees or official MIT grades.
        </footer>
      </div>
    </div>
  );
}
