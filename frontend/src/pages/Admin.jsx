// frontend/src/pages/Admin.jsx
import { useCallback, useEffect, useState } from "react";
import {
  createOperator,
  listOperators,
  registerOperatorKey,
  updateOperatorStatus,
} from "../api/operators.js";
import { deleteSubject, listSubjects, revokeSubject } from "../api/subjects.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Spinner from "../components/Spinner.jsx";
import { getSession, subscribe } from "../state/session.js";

const PAGE_SIZE = 10;

export default function Admin() {
  const [session, setSession] = useState(() => getSession());
  const [operators, setOperators] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [subjectsTotal, setSubjectsTotal] = useState(0);
  const [offset, setOffset] = useState(0);

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("ENROLLER");
  const [createdTotp, setCreatedTotp] = useState(null);

  const [keyOperatorId, setKeyOperatorId] = useState("");
  const [keyValue, setKeyValue] = useState("");

  const [pendingDelete, setPendingDelete] = useState(null);
  const [loading, setLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState(null);

  useEffect(() => subscribe(setSession), []);
  const degraded = Boolean(session.operator?.degraded);

  const refreshData = useCallback(async (currentOffset) => {
    setError(null);
    setLoading(true);
    try {
      const [opsRes, subjRes] = await Promise.allSettled([
        listOperators(),
        listSubjects({ limit: PAGE_SIZE, offset: currentOffset }),
      ]);
      if (opsRes.status === "fulfilled") {
        const list = Array.isArray(opsRes.value) ? opsRes.value : opsRes.value?.items || [];
        setOperators(list);
      }
      if (subjRes.status === "fulfilled") {
        const list = Array.isArray(subjRes.value) ? subjRes.value : subjRes.value?.items || [];
        setSubjects(list);
        setSubjectsTotal(subjRes.value?.total ?? list.length);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) {
        refreshData(offset);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [offset, refreshData]);

  async function handleCreateOperator(event) {
    event.preventDefault();
    if (degraded) return;
    setError(null);
    setStatusMessage("");
    setCreatedTotp(null);

    const submittedPassword = password;
    setPassword("");
    setLoading(true);
    try {
      const created = await createOperator({
        username,
        password: submittedPassword,
        role,
      });
      setCreatedTotp({
        username: created.username,
        secret: created.totp_secret,
        uri: created.totp_uri,
      });
      setUsername("");
      await refreshData(offset);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleRegisterKey(event) {
    event.preventDefault();
    if (degraded || !keyOperatorId) return;
    setError(null);
    setStatusMessage("");
    setLoading(true);
    try {
      await registerOperatorKey(keyOperatorId, keyValue);
      const target = operators.find((op) => op.id === keyOperatorId);
      setStatusMessage(`Clé publique enregistrée pour ${target?.username ?? keyOperatorId}.`);
      setKeyValue("");
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleOperatorStatus(operatorId, newStatus) {
    if (degraded) return;
    setError(null);
    setStatusMessage("");
    setLoading(true);
    try {
      await updateOperatorStatus(operatorId, newStatus);
      setStatusMessage(`Statut opérateur mis à jour : ${newStatus}.`);
      await refreshData(offset);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleRevokeSubject(pseudonym) {
    if (degraded) return;
    setError(null);
    setStatusMessage("");
    setLoading(true);
    try {
      await revokeSubject(pseudonym);
      setStatusMessage(`Sujet ${pseudonym} révoqué.`);
      await refreshData(offset);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirmDelete(pseudonym) {
    if (degraded) return;
    setError(null);
    setStatusMessage("");
    setLoading(true);
    try {
      await deleteSubject(pseudonym);
      setPendingDelete(null);
      setStatusMessage(`Sujet ${pseudonym} supprimé définitivement.`);
      await refreshData(offset);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <h2>Administration</h2>
      {degraded && (
        <p role="status" style={{ backgroundColor: "#fef3c7", padding: "0.75rem" }}>
          Mode dégradé actif : les actions de création, révocation et suppression sont masquées.
        </p>
      )}
      <ErrorBanner error={error} />
      {statusMessage && <p role="status">{statusMessage}</p>}
      {loading && <Spinner />}

      {!degraded && (
        <section>
          <h3>Créer un opérateur</h3>
          <form onSubmit={handleCreateOperator}>
            <label htmlFor="op-username">Identifiant</label>{" "}
            <input
              id="op-username"
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />{" "}
            <label htmlFor="op-password">Mot de passe</label>{" "}
            <input
              id="op-password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />{" "}
            <label htmlFor="op-role">Rôle</label>{" "}
            <select id="op-role" value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="ENROLLER">ENROLLER</option>
              <option value="IDENTIFIER">IDENTIFIER</option>
              <option value="AUDITOR">AUDITOR</option>
              <option value="ADMIN">ADMIN</option>
            </select>{" "}
            <button type="submit" disabled={loading}>
              Créer l&apos;opérateur
            </button>
          </form>

          {createdTotp && (
            <div role="region" aria-label="Secret TOTP unique" style={{ border: "1px solid #f59e0b", padding: "0.75rem", marginTop: "0.5rem" }}>
              <p>
                <strong>Secret TOTP (affiché une seule fois) pour {createdTotp.username} :</strong>{" "}
                <code>{createdTotp.secret}</code>
              </p>
              <p>
                URI : <code>{createdTotp.uri}</code>
              </p>
              <button type="button" onClick={() => setCreatedTotp(null)}>
                Masquer le secret
              </button>
            </div>
          )}
        </section>
      )}

      {!degraded && (
        <section style={{ marginTop: "1.5rem" }}>
          <h3>Enregistrer la clé publique d&apos;un opérateur</h3>
          <p className="muted">
            L&apos;opérateur génère sa clé dans son navigateur (tableau de bord) et vous transmet
            sa clé publique. Vérifiez son identité avant de l&apos;enregistrer.
          </p>
          <form onSubmit={handleRegisterKey}>
            <label htmlFor="key-operator">Opérateur</label>{" "}
            <select
              id="key-operator"
              value={keyOperatorId}
              onChange={(e) => setKeyOperatorId(e.target.value)}
              required
            >
              <option value="">— choisir —</option>
              {operators
                .filter((op) => op.role !== "AUDITOR")
                .map((op) => (
                  <option key={op.id} value={op.id}>
                    {op.username} ({op.role})
                  </option>
                ))}
            </select>{" "}
            <label htmlFor="key-value">Clé publique (base64)</label>{" "}
            <textarea
              id="key-value"
              rows={3}
              required
              value={keyValue}
              onChange={(e) => setKeyValue(e.target.value)}
            />{" "}
            <button type="submit" disabled={loading}>
              Enregistrer la clé
            </button>
          </form>
        </section>
      )}

      <section style={{ marginTop: "1.5rem" }}>
        <h3>Opérateurs</h3>
        {operators.length === 0 ? (
          <p>Aucun opérateur affiché.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Identifiant</th>
                <th>Rôle</th>
                <th>Statut</th>
                {!degraded && <th>Actions</th>}
              </tr>
            </thead>
            <tbody>
              {operators.map((op) => (
                <tr key={op.id}>
                  <td>{op.username}</td>
                  <td>{op.role}</td>
                  <td>{op.status}</td>
                  {!degraded && (
                    <td>
                      <button
                        type="button"
                        onClick={() => handleOperatorStatus(op.id, "SUSPENDED")}
                        disabled={loading}
                      >
                        Suspendre
                      </button>{" "}
                      <button
                        type="button"
                        onClick={() => handleOperatorStatus(op.id, "REVOKED")}
                        disabled={loading}
                      >
                        Révoquer
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section style={{ marginTop: "1.5rem" }}>
        <h3>Références biométriques ({subjectsTotal})</h3>
        {subjects.length === 0 ? (
          <p>Aucun sujet enregistré.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Pseudonyme</th>
                <th>Statut</th>
                {!degraded && <th>Actions</th>}
              </tr>
            </thead>
            <tbody>
              {subjects.map((subj) => (
                <tr key={subj.pseudonym}>
                  <td>{subj.pseudonym}</td>
                  <td>{subj.status}</td>
                  {!degraded && (
                    <td>
                      <button
                        type="button"
                        onClick={() => handleRevokeSubject(subj.pseudonym)}
                        disabled={loading}
                      >
                        Révoquer sujet
                      </button>{" "}
                      {pendingDelete === subj.pseudonym ? (
                        <span>
                          <strong>Cette action est irréversible.</strong>{" "}
                          <button
                            type="button"
                            onClick={() => handleConfirmDelete(subj.pseudonym)}
                            disabled={loading}
                          >
                            Confirmer la suppression
                          </button>{" "}
                          <button
                            type="button"
                            onClick={() => setPendingDelete(null)}
                            disabled={loading}
                          >
                            Annuler
                          </button>
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setPendingDelete(subj.pseudonym)}
                          disabled={loading}
                        >
                          Supprimer
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}

        <div style={{ marginTop: "0.5rem" }}>
          <button
            type="button"
            onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
            disabled={offset === 0 || loading}
          >
            Précédent
          </button>{" "}
          <button
            type="button"
            onClick={() => setOffset((o) => o + PAGE_SIZE)}
            disabled={offset + PAGE_SIZE >= subjectsTotal || loading}
          >
            Suivant
          </button>
        </div>
      </section>
    </section>
  );
}
