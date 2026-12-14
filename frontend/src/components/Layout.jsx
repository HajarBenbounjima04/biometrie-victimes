// frontend/src/components/Layout.jsx
import { useEffect, useState } from "react";
import { Link, Outlet, useNavigate } from "react-router-dom";
import { logout } from "../api/auth.js";
import { getSession, subscribe } from "../state/session.js";

const ROLE_LINKS = {
  ENROLLER: [
    { to: "/enroll", label: "Enrôlement" },
    { to: "/subjects", label: "Dossiers" },
  ],
  IDENTIFIER: [
    { to: "/verify", label: "Vérification 1:1" },
    { to: "/identify", label: "Identification 1:N" },
  ],
  ADMIN: [
    { to: "/admin", label: "Administration" },
    { to: "/subjects", label: "Dossiers" },
  ],
  AUDITOR: [
    { to: "/audit", label: "Journal d'audit" },
    { to: "/subjects", label: "Dossiers" },
  ],
};

export default function Layout() {
  const navigate = useNavigate();
  const [session, setSession] = useState(() => getSession());

  useEffect(() => subscribe(setSession), []);

  const role = session.operator?.role;
  const degraded = Boolean(session.operator?.degraded);
  const roleLinks = (ROLE_LINKS[role] || []).filter(
    (item) => !(degraded && item.to === "/enroll")
  );

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div>
      <header>
        <h1>Plateforme Biométrique Multimodale</h1>
        <div>
          <span>
            Opérateur : {session.operator?.id || "—"} ({role || "—"})
          </span>{" "}
          <button type="button" onClick={handleLogout}>
            Déconnexion
          </button>
        </div>
        <nav aria-label="Navigation principale">
          <Link to="/">Tableau de bord</Link>
          {roleLinks.map((item) => (
            <span key={item.to}>
              {" | "}
              <Link to={item.to}>{item.label}</Link>
            </span>
          ))}
        </nav>
      </header>

      {degraded && (
        <div role="status" style={{ backgroundColor: "#fef3c7", padding: "0.75rem" }}>
          Mode dégradé actif : les opérations d&apos;écriture sont désactivées.
        </div>
      )}

      <main>
        <Outlet />
      </main>
    </div>
  );
}
