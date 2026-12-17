// frontend/src/components/KeyActivation.jsx
import { useEffect, useState } from "react";
import { request } from "../api/client.js";
import { loadKeyPair, saveKeyPair } from "../crypto/idb.js";
import { exportPublicKeySpkiB64, generateOperatorKeyPair } from "../crypto/keys.js";

export default function KeyActivation({ operatorId, selfRegister = true }) {
  const [publicKey, setPublicKey] = useState("");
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
      if (selfRegister) {
        await request(`/operators/${encodeURIComponent(operatorId)}/pubkey`, {
          method: "POST",
          body: { pubkey_spki_b64: pubkeySpkiB64 },
        });
      }
      await saveKeyPair(operatorId, keyPair);
      setHasLocalKey(true);
      if (selfRegister) {
        setPublicKey("");
        setStatusMessage("Clé cryptographique activée et enregistrée avec succès.");
      } else {
        setPublicKey(pubkeySpkiB64);
        setStatusMessage(
          "Clé générée dans ce navigateur. Transmettez la clé publique ci-dessous à l'administrateur, qui doit l'enregistrer."
        );
      }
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

      {publicKey && (
        <div>
          <label htmlFor="public-key-out">Clé publique à transmettre à l&apos;administrateur</label>
          <textarea id="public-key-out" readOnly rows={3} value={publicKey} />
          <button
            type="button"
            onClick={() => navigator.clipboard?.writeText(publicKey)}
          >
            Copier la clé publique
          </button>
        </div>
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
