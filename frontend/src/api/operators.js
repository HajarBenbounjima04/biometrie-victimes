// frontend/src/api/operators.js
/**
 * Appels API d'administration des opérateurs.
 */

import { request, signedRequest } from "./client.js";

export async function listOperators() {
  return request("/operators/", { method: "GET" });
}

export async function createOperator({ username, password, role }) {
  return signedRequest("/operators/", {
    method: "POST",
    body: { username: username.trim(), password, role },
  });
}

export async function updateOperatorStatus(operatorId, status) {
  return signedRequest(`/operators/${encodeURIComponent(operatorId)}/status`, {
    method: "PATCH",
    body: { status: status.toLowerCase() },
  });
}

/** L'ADMIN enregistre la clé publique (SPKI base64) d'un opérateur. */
export async function registerOperatorKey(operatorId, pubkeySpkiB64) {
  return request(`/operators/${encodeURIComponent(operatorId)}/pubkey`, {
    method: "POST",
    body: { pubkey_spki_b64: pubkeySpkiB64.trim() },
  });
}
