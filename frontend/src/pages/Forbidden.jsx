// frontend/src/pages/Forbidden.jsx
import { Link } from "react-router-dom";

export default function Forbidden() {
  return (
    <main>
      <h1>403 — Accès refusé</h1>
      <p>Votre rôle ne permet pas d&apos;accéder à cette page.</p>
      <Link to="/">Retour au tableau de bord</Link>
    </main>
  );
}
