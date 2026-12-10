// frontend/src/pages/Audit.jsx
import { useCallback, useEffect, useState } from "react";
import { listAudit, verifyAuditChain } from "../api/audit.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Spinner from "../components/Spinner.jsx";

const PAGE_SIZE = 20;

export default function Audit() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [verifyReport, setVerifyReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadAudit = useCallback(async (currentOffset, filters) => {
    setError(null);
    setLoading(true);
    try {
      const data = await listAudit({
        limit: PAGE_SIZE,
        offset: currentOffset,
        ...filters,
      });
      setItems(data.items || []);
      setTotal(data.total ?? 0);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) {
        loadAudit(offset, { action, actor, from, to });
      }
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [offset, loadAudit]);

  function handleFilterSubmit(event) {
    event.preventDefault();
    setOffset(0);
    loadAudit(0, { action, actor, from, to });
  }

  async function handleVerifyChain() {
    setError(null);
    setLoading(true);
    try {
      const report = await verifyAuditChain();
      setVerifyReport(report);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <h2>Journal d&apos;audit</h2>

      <ErrorBanner error={error} />

      <div style={{ marginBottom: "1rem" }}>
        <button type="button" onClick={handleVerifyChain} disabled={loading}>
          Vérifier la chaîne
        </button>{" "}
        {loading && <Spinner />}
      </div>

      {verifyReport && (
        <div
          role="status"
          style={{
            padding: "0.75rem",
            marginBottom: "1rem",
            backgroundColor: verifyReport.ok ? "#dcfce7" : "#fee2e2",
            color: verifyReport.ok ? "#166534" : "#991b1b",
          }}
        >
          {verifyReport.ok ? (
            <strong>
              Chaîne valide (OK) — {verifyReport.checked} entrée(s) vérifiée(s).
            </strong>
          ) : (
            <strong>
              Rupture détectée à l&apos;entrée n° {verifyReport.first_bad_id} (raison :{" "}
              {verifyReport.reason}).
            </strong>
          )}
        </div>
      )}

      <form onSubmit={handleFilterSubmit} style={{ marginBottom: "1rem" }}>
        <label htmlFor="audit-action">Action</label>{" "}
        <input
          id="audit-action"
          type="text"
          value={action}
          onChange={(e) => setAction(e.target.value)}
        />{" "}
        <label htmlFor="audit-actor">Acteur</label>{" "}
        <input
          id="audit-actor"
          type="text"
          value={actor}
          onChange={(e) => setActor(e.target.value)}
        />{" "}
        <label htmlFor="audit-from">De</label>{" "}
        <input
          id="audit-from"
          type="text"
          placeholder="2026-12-01"
          value={from}
          onChange={(e) => setFrom(e.target.value)}
        />{" "}
        <label htmlFor="audit-to">À</label>{" "}
        <input
          id="audit-to"
          type="text"
          placeholder="2026-12-31"
          value={to}
          onChange={(e) => setTo(e.target.value)}
        />{" "}
        <button type="submit" disabled={loading}>
          Filtrer
        </button>
      </form>

      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>Horodatage</th>
            <th>Acteur</th>
            <th>Action</th>
            <th>Cible</th>
            <th>Résultat</th>
            <th>Détails</th>
          </tr>
        </thead>
        <tbody>
          {items.map((row) => (
            <tr key={row.id}>
              <td>{row.id}</td>
              <td>{row.ts}</td>
              <td>{row.actor || "—"}</td>
              <td>{row.action}</td>
              <td>{row.target || "—"}</td>
              <td>{row.result}</td>
              <td>{JSON.stringify(row.details || {})}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ marginTop: "0.5rem" }}>
        <span>Total : {total}</span>{" "}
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
          disabled={offset + PAGE_SIZE >= total || loading}
        >
          Suivant
        </button>
      </div>
    </section>
  );
}
