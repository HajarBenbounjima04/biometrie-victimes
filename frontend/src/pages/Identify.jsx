// frontend/src/pages/Identify.jsx
import { useState } from "react";
import { identifySubject, validateDecision } from "../api/decisions.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import ImagePicker from "../components/ImagePicker.jsx";
import Spinner from "../components/Spinner.jsx";
import ZoneBadge from "../components/ZoneBadge.jsx";

export default function Identify() {
  const [faceFile, setFaceFile] = useState(null);
  const [fingerFile, setFingerFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [candidates, setCandidates] = useState([]);
  const [decisionId, setDecisionId] = useState(null);
  const [decisionZone, setDecisionZone] = useState(null);
  const [validationStatus, setValidationStatus] = useState("");
  const [error, setError] = useState(null);

  async function handleSubmit(event) {
    event.preventDefault();
    setError(null);
    setCandidates([]);
    setDecisionId(null);
    setDecisionZone(null);
    setValidationStatus("");

    if (!faceFile && !fingerFile) {
      setError("Fournissez au moins une image (visage ou empreinte).");
      return;
    }

    setLoading(true);
    try {
      const data = await identifySubject({ faceFile, fingerFile });
      setCandidates(data.candidates || []);
      setDecisionId(data.decision_id);
      setDecisionZone(data.zone);
    } catch (err) {
      setError(err);
    } finally {
      setFaceFile(null);
      setFingerFile(null);
      setLoading(false);
    }
  }

  async function handleValidate(outcome) {
    if (!decisionId) return;
    setError(null);
    setLoading(true);
    try {
      await validateDecision(decisionId, { outcome });
      setValidationStatus(`Validation enregistrée : ${outcome}.`);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <h2>Identification 1:N</h2>

      <p role="note" style={{ backgroundColor: "#e0f2fe", padding: "0.75rem", fontWeight: "bold" }}>
        Aide au tri. Une personne doit valider. Confirmer par les méthodes de référence.
      </p>

      <ErrorBanner error={error} />

      <form onSubmit={handleSubmit}>
        <ImagePicker
          id="identify-face"
          label="Photo visage"
          file={faceFile}
          onChange={setFaceFile}
          disabled={loading}
        />

        <ImagePicker
          id="identify-finger"
          label="Image empreinte"
          file={fingerFile}
          onChange={setFingerFile}
          disabled={loading}
        />

        <button type="submit" disabled={loading}>
          {loading ? "Recherche..." : "Identifier (1:N)"}
        </button>
        {loading && <Spinner label="Recherche des candidats..." />}
      </form>

      {candidates.length > 0 && (
        <ol style={{ marginTop: "1rem" }}>
          {candidates.map((cand, index) => (
            <li
              key={cand.pseudonym || index}
              style={{ marginBottom: "1rem", padding: "0.75rem", border: "1px solid #cbd5e1" }}
            >
              <div>
                <strong>
                  Rang {cand.rank ?? index + 1} — {cand.pseudonym}
                </strong>{" "}
                <ZoneBadge zone={cand.zone} />{" "}
                {cand.ambiguous && (
                  <span
                    style={{
                      backgroundColor: "#fde68a",
                      color: "#78350f",
                      padding: "0.15rem 0.5rem",
                      fontWeight: "bold",
                    }}
                  >
                    Ambigu
                  </span>
                )}
              </div>
              <p>
                Score visage : {cand.face_score ?? "—"} · Score empreinte :{" "}
                {cand.finger_score ?? "—"} · Score fusionné : <strong>{cand.fused_score}</strong>
              </p>
            </li>
          ))}
        </ol>
      )}

      {decisionZone && (
        <p>
          Zone globale : <ZoneBadge zone={decisionZone} />
        </p>
      )}
      {decisionId && candidates.length === 0 && (
        <p>Aucun candidat n&apos;a été trouvé pour cette décision.</p>
      )}
      {decisionId && !validationStatus && (
        <div>
          <p>La validation porte sur l&apos;ensemble de la décision d&apos;identification.</p>
          <button type="button" onClick={() => handleValidate("CONFIRMED")} disabled={loading}>
            Confirmer
          </button>{" "}
          <button type="button" onClick={() => handleValidate("REJECTED")} disabled={loading}>
            Rejeter
          </button>
        </div>
      )}
      {validationStatus && <p role="status">{validationStatus}</p>}
    </section>
  );
}
