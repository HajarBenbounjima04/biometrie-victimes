// frontend/src/api/decisions.js
/**
 * Appels API pour la vérification 1:1, l'identification 1:N et la validation humaine.
 */

import { signedRequest } from "./client.js";

export async function verifySubject({ pseudonym, faceFile, fingerFile }) {
  const formData = new FormData();
  formData.append("pseudonym", pseudonym.trim());
  if (faceFile) formData.append("face", faceFile);
  if (fingerFile) formData.append("fingerprint", fingerFile);

  return signedRequest("/verify", {
    method: "POST",
    body: formData,
    timeoutMs: 120000,
  });
}

export async function identifySubject({ faceFile, fingerFile }) {
  const formData = new FormData();
  if (faceFile) formData.append("face", faceFile);
  if (fingerFile) formData.append("fingerprint", fingerFile);

  return signedRequest("/identify", {
    method: "POST",
    body: formData,
    timeoutMs: 120000,
  });
}

export async function validateDecision(decisionId, { outcome, comment = "" }) {
  const trimmed = comment.trim();
  return signedRequest(`/decisions/${encodeURIComponent(decisionId)}/validate`, {
    method: "POST",
    body: trimmed ? { outcome, comment: trimmed } : { outcome },
  });
}
