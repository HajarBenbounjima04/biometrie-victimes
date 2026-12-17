// frontend/src/pages/Dashboard.jsx
import { useEffect, useState } from "react";
import KeyActivation from "../components/KeyActivation.jsx";
import { getSession, subscribe } from "../state/session.js";

export default function Dashboard() {
  const [session, setSession] = useState(() => getSession());

  useEffect(() => subscribe(setSession), []);
  const role = session.operator?.role;

  return (
    <section>
      <h2>Tableau de bord</h2>
      <p>
        Connecté en tant que <strong>{session.operator?.id}</strong> (rôle :{" "}
        <strong>{session.operator?.role}</strong>).
      </p>
      <p>Prototype académique — toute correspondance biométrique requiert une validation humaine.</p>
      {role === "AUDITOR" ? (
        <p>Ce rôle ne signe aucune action : aucune clé n&apos;est nécessaire.</p>
      ) : (
        <KeyActivation operatorId={session.operator?.id} selfRegister={role !== "IDENTIFIER"} />
      )}
    </section>
  );
}
