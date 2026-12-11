// frontend/src/pages/Dashboard.jsx
import { useEffect, useState } from "react";
import KeyActivation from "../components/KeyActivation.jsx";
import { getSession, subscribe } from "../state/session.js";

export default function Dashboard() {
  const [session, setSession] = useState(() => getSession());

  useEffect(() => subscribe(setSession), []);

  return (
    <section>
      <h2>Tableau de bord</h2>
      <p>
        Connecté en tant que <strong>{session.operator?.id}</strong> (rôle :{" "}
        <strong>{session.operator?.role}</strong>).
      </p>
      <p>Prototype académique — toute correspondance biométrique requiert une validation humaine.</p>
      <KeyActivation operatorId={session.operator?.id} />
    </section>
  );
}
