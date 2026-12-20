// frontend/src/api/subjects.js
/**
 * Appels API pour le cycle de vie des sujets (enrôlement).
 */

import { request, signedRequest } from "./client.js";

export async function enrollSubject({ faceFile, fingerFile, label }) {
  const formData = new FormData();
  if (faceFile) {
    formData.append("image", faceFile);
  }
  if (fingerFile) {
    formData.append("finger", fingerFile);
  }
  if (label && label.trim()) {
    formData.append("label", label.trim());
  }

  return signedRequest("/subjects/", {
    method: "POST",
    body: formData,
    timeoutMs: 120000,
  });
}

export async function listSubjects({ limit = 10, offset = 0 } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return request(`/subjects?${params.toString()}`, { method: "GET" });
}

export async function revokeSubject(pseudonym) {
  return signedRequest(`/subjects/${encodeURIComponent(pseudonym)}/revoke`, {
    method: "POST",
  });
}

export async function deleteSubject(pseudonym) {
  return signedRequest(`/subjects/${encodeURIComponent(pseudonym)}`, {
    method: "DELETE",
  });
}
