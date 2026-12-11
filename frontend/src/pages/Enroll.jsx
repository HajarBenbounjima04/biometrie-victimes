// frontend/src/pages/Enroll.jsx
import { useEffect, useState } from "react";
import ErrorBanner from "../components/ErrorBanner.jsx";
import ImagePicker from "../components/ImagePicker.jsx";
import Spinner from "../components/Spinner.jsx";
import { enrollSubject } from "../api/subjects.js";
import { getSession, subscribe } from "../state/session.js";

export default function Enroll() {
  const [session, setSession] = useState(() => getSession());
  const [faceFile, setFaceFile] = useState(null);
  const [fingerFile, setFingerFile] = useState(null);
  const [label, setLabel] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => subscribe(setSession), []);

  const degraded = Boolean(session.operator?.degraded);

  async function handleSubmit(event) {
    event.preventDefault();
    if (degraded) return;

    setError(null);
    setResult(null);
    if (!faceFile && !fingerFile) {
      setError("Sélectionnez au moins une image (visage ou empreinte).");
      return;
    }

    setLoading(true);
    try {
      const data = await enrollSubject({ faceFile, fingerFile, label });
      setResult(data);
      setLabel("");
    } catch (err) {
      setError(err);
    } finally {
      setFaceFile(null);
      setFingerFile(null);
      setLoading(false);
    }
  }

  return (
    <section>
      <h2>Enrôlement d&apos;un sujet</h2>

      {degraded && (
        <p role="status" style={{ backgroundColor: "#fef3c7", padding: "0.75rem" }}>
          Enrôlement désactivé : votre session est en mode dégradé.
        </p>
      )}

      <ErrorBanner error={error} />

      <form onSubmit={handleSubmit}>
        <ImagePicker
          id="enroll-face"
          label="Photo visage"
          file={faceFile}
          onChange={setFaceFile}
          disabled={degraded || loading}
        />

        <ImagePicker
          id="enroll-finger"
          label="Image empreinte"
          file={fingerFile}
          onChange={setFingerFile}
          disabled={degraded || loading}
        />

        <div>
          <label htmlFor="enroll-label">Libellé optionnel</label>
          <input
            id="enroll-label"
            type="text"
            maxLength={200}
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            disabled={degraded || loading}
          />
        </div>

        <button type="submit" disabled={degraded || loading}>
          {loading ? "Enrôlement..." : "Enrôler"}
        </button>
        {loading && <Spinner label="Extraction et chiffrement en cours..." />}
      </form>

      {result && (
        <div role="status" style={{ marginTop: "1rem", padding: "0.75rem", border: "1px solid #16a34a" }}>
          <p>
            <strong>Sujet enrôlé — Pseudonyme :</strong> {result.pseudonym}
          </p>
          <p>
            Modalité : {result.modality || "multimodal"} · Version : {result.version ?? 1}
          </p>
          {result.quality && <p>Résumé qualité : {JSON.stringify(result.quality)}</p>}
        </div>
      )}
    </section>
  );
}
