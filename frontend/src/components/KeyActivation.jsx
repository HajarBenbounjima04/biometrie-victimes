// frontend/src/components/KeyActivation.jsx
import { useEffect, useState } from "react";
import { request } from "../api/client.js";
import { loadKeyPair, saveKeyPair } from "../crypto/idb.js";
import { exportPublicKeySpkiB64, generateOperatorKeyPair } from "../crypto/keys.js";

export default function KeyActivation({ operatorId }) {
  const [hasLocalKey, setHasLocalKey] = useState(false);
  const [loading, setLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    if (!operatorId) return undefined;

    loadKeyPair(operatorId)
      .then((pair) => {
        if (active) setHasLocalKey(Boolean(pair));
      })
      .catch(() => {
        if (active) setHasLocalKey(false);
      });

    return () => {
      active = false;
    };
  }, [operatorId]);

  async function handleActivate() {
    if (!operatorId) return;
    setLoading(true);
    setError("");
    setStatusMessage("");

    try {
      const keyPair = await generateOperatorKeyPair();
      const pubkeySpkiB64 = await exportPublicKeySpkiB64(keyPair.publicKey);
      await request(`/operators/${encodeURIComponent(operatorId)}/pubkey`, {
        method: "POST",
        body: { pubkey_spki_b64: pubkeySpkiB64 },
      });
      await saveKeyPair(operatorId, keyPair);
      setHasLocalKey(true);
      setStatusMessage("Clé cryptographique activée et enregistrée avec succès.");
    } catch (err) {
      setError(
        err?.message || "Impossible d'activer ou d'enregistrer la clé publique."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section aria-labelledby="key-activation-title">
      <h3 id="key-activation-title">Clé cryptographique de signature (ECDSA P-256)</h3>
      <p>
        Statut local :{" "}
        <strong>{hasLocalKey ? "Clé présente dans ce navigateur" : "Aucune clé locale"}</strong>
      </p>

      {statusMessage && (
        <p role="status" style={{ color: "#15803d", fontWeight: "bold" }}>
          {statusMessage}
        </p>
      )}
      {error && (
        <p role="alert" style={{ color: "#b91c1c", fontWeight: "bold" }}>
          {error}
        </p>
      )}

      <button type="button" onClick={handleActivate} disabled={loading || !operatorId}>
        {loading
          ? "Activation en cours..."
          : hasLocalKey
            ? "Renouveler ma clé"
            : "Activer ma clé"}
      </button>
    </section>
  );
}
