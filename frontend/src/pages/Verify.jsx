// frontend/src/pages/Verify.jsx
import { useState } from "react";
import { validateDecision, verifySubject } from "../api/decisions.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import ImagePicker from "../components/ImagePicker.jsx";
import Spinner from "../components/Spinner.jsx";
import ZoneBadge from "../components/ZoneBadge.jsx";

export default function Verify() {
  const [pseudonym, setPseudonym] = useState("");
  const [faceFile, setFaceFile] = useState(null);
  const [fingerFile, setFingerFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [validationStatus, setValidationStatus] = useState("");
  const [error, setError] = useState(null);

  async function handleSubmit(event) {
    event.preventDefault();
    setError(null);
    setResult(null);
    setValidationStatus("");

    if (!faceFile && !fingerFile) {
      setError("Fournissez au moins une image (visage ou empreinte).");
      return;
    }

    setLoading(true);
    try {
      const data = await verifySubject({ pseudonym, faceFile, fingerFile });
      setResult(data);
    } catch (err) {
      setError(err);
    } finally {
      setFaceFile(null);
      setFingerFile(null);
      setLoading(false);
    }
  }

  async function handleValidate(decision) {
    if (!result?.decision_id) return;
    setError(null);
    setLoading(true);
    try {
      await validateDecision(result.decision_id, { outcome: decision });
      setValidationStatus(`Décision enregistrée : ${decision}.`);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <h2>Vérification 1:1</h2>

      <ErrorBanner error={error} />

      <form onSubmit={handleSubmit}>
        <div>
          <label htmlFor="verify-pseudonym">Pseudonyme du sujet</label>
          <input
            id="verify-pseudonym"
            type="text"
            required
            value={pseudonym}
            onChange={(e) => setPseudonym(e.target.value)}
            disabled={loading}
          />
        </div>

        <ImagePicker
          id="verify-face"
          label="Photo visage"
          file={faceFile}
          onChange={setFaceFile}
          disabled={loading}
        />

        <ImagePicker
          id="verify-finger"
          label="Image empreinte"
          file={fingerFile}
          onChange={setFingerFile}
          disabled={loading}
        />

        <button type="submit" disabled={loading}>
          {loading ? "Vérification..." : "Vérifier"}
        </button>
        {loading && <Spinner label="Comparaison 1:1 en cours..." />}
      </form>

      {result && (
        <div style={{ marginTop: "1rem", padding: "0.75rem", border: "1px solid #cbd5e1" }}>
          <ZoneBadge zone={result.zone} />
          <p>Mode : {result.mode || "—"}</p>
          <p>
            Score visage : {result.scores?.face ?? "—"} · Score empreinte :{" "}
            {result.scores?.fingerprint ?? "—"} · Score fusionné :{" "}
            <strong>{result.fused_score ?? "—"}</strong>
          </p>

          {result.zone === "ACCEPT" && (
            <p>
              <strong>Une validation humaine est requise.</strong>
            </p>
          )}

          {result.decision_id && !validationStatus && (
            <div>
              <button type="button" onClick={() => handleValidate("CONFIRMED")} disabled={loading}>
                Valider la correspondance
              </button>{" "}
              <button type="button" onClick={() => handleValidate("REJECTED")} disabled={loading}>
                Rejeter
              </button>
            </div>
          )}

          {validationStatus && <p role="status">{validationStatus}</p>}
        </div>
      )}
    </section>
  );
}
