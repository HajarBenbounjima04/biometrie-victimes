// frontend/src/pages/NotFound.jsx
import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <main>
      <h1>404 — Page introuvable</h1>
      <p>La page demandée n&apos;existe pas.</p>
      <Link to="/">Retour au tableau de bord</Link>
    </main>
  );
}
