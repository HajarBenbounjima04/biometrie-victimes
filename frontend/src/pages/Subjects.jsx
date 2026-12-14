// frontend/src/pages/Subjects.jsx
import { useEffect, useState } from "react";
import ErrorBanner from "../components/ErrorBanner.jsx";
import ImagePicker from "../components/ImagePicker.jsx";
import Spinner from "../components/Spinner.jsx";
import { getSubject, reenrollSubject } from "../api/subjectDetail.js";
import { listSubjects } from "../api/subjects.js";
import { getSession, subscribe } from "../state/session.js";

const PAGE_SIZE = 10;

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString("fr-FR");
}

export default function Subjects() {
  const [session, setSession] = useState(() => getSession());
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [faceFile, setFaceFile] = useState(null);
  const [fingerFile, setFingerFile] = useState(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => subscribe(setSession), []);

  const role = session.operator?.role;
  const degraded = Boolean(session.operator?.degraded);
  const canReenroll = role === "ENROLLER" && !degraded;

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await listSubjects({ limit: PAGE_SIZE, offset });
        if (cancelled) return;
        setItems(data.items || []);
        setTotal(data.total ?? 0);
      } catch (err) {
        if (!cancelled) setError(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [offset]);

  async function openDetail(pseudonym) {
    setDetailLoading(true);
    setError(null);
    setMessage("");
    setFaceFile(null);
    setFingerFile(null);
    try {
      setDetail(await getSubject(pseudonym));
    } catch (err) {
      setDetail(null);
      setError(err);
    } finally {
      setDetailLoading(false);
    }
  }

  async function handleReenroll(event) {
    event.preventDefault();
    if (!detail || !canReenroll) return;
    setError(null);
    setMessage("");
    if (!faceFile && !fingerFile) {
      setError("Sélectionnez au moins une image (visage ou empreinte).");
      return;
    }
    setSaving(true);
    try {
      const data = await reenrollSubject({
        pseudonym: detail.pseudonym,
        faceFile,
        fingerFile,
      });
      setMessage(`Nouvelle version enregistrée (version ${data.version ?? "?"}).`);
      setDetail(await getSubject(detail.pseudonym));
    } catch (err) {
      setError(err);
    } finally {
      setFaceFile(null);
      setFingerFile(null);
      setSaving(false);
    }
  }

  const page = Math.floor(offset / PAGE_SIZE) + 1;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <section>
      <h2>Dossiers biométriques</h2>
      <p className="muted">
        Les sujets sont identifiés par un pseudonyme : aucun nom, aucune image et aucun gabarit n&apos;est
        affiché.
      </p>

      <ErrorBanner error={error} />

      <table>
        <thead>
          <tr>
            <th>Pseudonyme</th>
            <th>Statut</th>
            <th>Date de création</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {items.length === 0 && (
            <tr>
              <td colSpan={4}>{loading ? "Chargement…" : "Aucun sujet enregistré."}</td>
            </tr>
          )}
          {items.map((subject) => (
            <tr key={subject.pseudonym}>
              <td>
                <code>{subject.pseudonym}</code>
              </td>
              <td>
                <span className="pill" data-status={subject.status}>
                  {subject.status}
                </span>
              </td>
              <td>{formatDate(subject.created_at)}</td>
              <td>
                <button type="button" onClick={() => openDetail(subject.pseudonym)}>
                  Détails
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="toolbar">
        <button
          type="button"
          onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
          disabled={loading || offset === 0}
        >
          Précédent
        </button>
        <button
          type="button"
          onClick={() => setOffset(offset + PAGE_SIZE)}
          disabled={loading || offset + PAGE_SIZE >= total}
        >
          Suivant
        </button>
        <span className="muted">
          Page {page} / {pages} — {total} sujet(s)
        </span>
        {loading && <Spinner />}
      </div>

      {detailLoading && <Spinner label="Chargement du dossier..." />}

      {detail && (
        <div className="panel" aria-label="Détail du dossier">
          <h3>Dossier {detail.pseudonym}</h3>
          <dl className="facts">
            <dt>Statut</dt>
            <dd>
              <span className="pill" data-status={detail.status}>
                {detail.status}
              </span>
            </dd>
            <dt>Créé le</dt>
            <dd>{formatDate(detail.created_at)}</dd>
          </dl>

          <table>
            <thead>
              <tr>
                <th>Modalité</th>
                <th>Version</th>
                <th>Statut du gabarit</th>
              </tr>
            </thead>
            <tbody>
              {(detail.templates || []).map((tpl) => (
                <tr key={`${tpl.modality}-${tpl.version}`}>
                  <td>{tpl.modality}</td>
                  <td>{tpl.version}</td>
                  <td>
                    <span className="pill" data-status={tpl.status}>
                      {tpl.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {canReenroll && detail.status === "active" && (
            <form onSubmit={handleReenroll}>
              <h3>Mettre à jour le gabarit</h3>
              <p className="muted">
                Une nouvelle version est créée pour chaque modalité fournie ; l&apos;ancienne est archivée.
              </p>
              <ImagePicker
                id="reenroll-face"
                label="Nouvelle photo visage"
                file={faceFile}
                onChange={setFaceFile}
                disabled={saving}
              />
              <ImagePicker
                id="reenroll-finger"
                label="Nouvelle image empreinte"
                file={fingerFile}
                onChange={setFingerFile}
                disabled={saving}
              />
              <button type="submit" disabled={saving}>
                {saving ? "Mise à jour..." : "Enregistrer une nouvelle version"}
              </button>
              {saving && <Spinner label="Extraction et chiffrement en cours..." />}
            </form>
          )}

          {message && (
            <p role="status" style={{ backgroundColor: "#dcfce7", color: "#166534", padding: "0.6rem 0.8rem" }}>
              {message}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
