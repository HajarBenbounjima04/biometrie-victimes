// frontend/src/crypto/sign.js
/**
 * Signature ECDSA P-256 SHA-256 au format WebCrypto brut r||s (64 octets) encodé en base64url.
 */

import { getSession } from "../state/session.js";
import { loadKeyPair } from "./idb.js";
import { getSubtleCrypto } from "./keys.js";

export function toBase64Url(bytes) {
  let binary = "";
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function buildChallengeMessage(nonce, timestamp, method, path) {
  const normalizedMethod = String(method || "GET").toUpperCase();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${nonce}|${timestamp}|${normalizedMethod}|${normalizedPath}`;
}

export async function signChallenge(nonce, timestamp, method, path, explicitPrivateKey = null) {
  const subtle = getSubtleCrypto();

  let privateKey = explicitPrivateKey;
  if (!privateKey) {
    const operatorId = getSession().operator?.id;
    if (!operatorId) {
      throw new Error("Opérateur non authentifié : impossible de charger la clé privée.");
    }
    const pair = await loadKeyPair(operatorId);
    if (!pair?.privateKey) {
      throw new Error("Aucune clé cryptographique locale. Veuillez activer votre clé.");
    }
    privateKey = pair.privateKey;
  }

  const message = buildChallengeMessage(nonce, timestamp, method, path);
  const encoded = new TextEncoder().encode(message);

  const signatureBuffer = await subtle.sign(
    { name: "ECDSA", hash: "SHA-256" },
    privateKey,
    encoded
  );

  const rawBytes = new Uint8Array(signatureBuffer);
  if (rawBytes.length !== 64) {
    throw new Error(`Longueur de signature ECDSA P-256 inattendue : ${rawBytes.length} octets.`);
  }

  return toBase64Url(rawBytes);
}
