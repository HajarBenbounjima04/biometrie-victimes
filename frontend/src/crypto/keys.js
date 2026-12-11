// frontend/src/crypto/keys.js
/**
 * Génération de paire de clés ECDSA P-256 non exportable (WebCrypto)
 * et export de la clé publique au format SPKI base64.
 */

export function getSubtleCrypto() {
  const subtle = globalThis.crypto?.subtle;
  if (!subtle) {
    throw new Error(
      "WebCrypto indisponible : un contexte sécurisé (HTTPS ou localhost) est requis."
    );
  }
  return subtle;
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

export async function generateOperatorKeyPair() {
  const subtle = getSubtleCrypto();
  return subtle.generateKey(
    {
      name: "ECDSA",
      namedCurve: "P-256",
    },
    false, // Clé privée strictement non extractable
    ["sign", "verify"]
  );
}

export async function exportPublicKeySpkiB64(publicKey) {
  const subtle = getSubtleCrypto();
  const spkiBuffer = await subtle.exportKey("spki", publicKey);
  return arrayBufferToBase64(spkiBuffer);
}
