import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";

const NAV = [
  { to: "/", label: "Painel", icon: "▦" },
  { to: "/documentos", label: "Documentos", icon: "▤" },
  { to: "/colaboradores", label: "Colaboradores", icon: "◉" },
  { to: "/tipos", label: "Tipos de documento", icon: "◇" },
  { to: "/alertas", label: "Alertas", icon: "◔" },
  { to: "/configuracoes", label: "Configurações", icon: "⚙" },
];

export default function Layout() {
  const { user, org, logout } = useAuth();
  const [open, setOpen] = useState(false);
  return (
    <div className="shell">
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="brand">
          <span className="brand-mark" aria-hidden>✓</span>
          <span>PrazoCerto</span>
        </div>
        <nav onClick={() => setOpen(false)}>
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === "/"} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
              <span className="nav-icon" aria-hidden>{n.icon}</span>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="org-name" title={org?.name}>{org?.name}</div>
          <div className="muted small">{user?.name} · {user?.role === "admin" ? "administrador" : "membro"}</div>
          <button className="btn btn-ghost btn-sm" onClick={logout}>Sair</button>
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setOpen(!open)} aria-label="Menu">☰</button>
          <span className="topbar-org">{org?.name}</span>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
