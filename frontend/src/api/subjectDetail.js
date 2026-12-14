// frontend/src/api/subjectDetail.js
/**
 * Détail d'un sujet et mise à jour (ré-enrôlement) : nouvelle version du gabarit,
 * l'ancienne est archivée côté serveur. Aucun gabarit ni libellé n'est renvoyé.
 */

import { request, signedRequest } from "./client.js";

export async function getSubject(pseudonym) {
  return request(`/subjects/${encodeURIComponent(pseudonym)}`, { method: "GET" });
}

export async function reenrollSubject({ pseudonym, faceFile, fingerFile }) {
  const formData = new FormData();
  if (faceFile) formData.append("image", faceFile);
  if (fingerFile) formData.append("finger", fingerFile);

  return signedRequest(`/subjects/${encodeURIComponent(pseudonym)}`, {
    method: "PUT",
    body: formData,
  });
}
