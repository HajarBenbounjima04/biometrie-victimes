// frontend/src/api/subjects.js
/**
 * Appels API pour le cycle de vie des sujets (enrôlement).
 */

import { signedRequest } from "./client.js";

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
  });
}
