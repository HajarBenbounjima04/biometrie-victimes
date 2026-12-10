// frontend/src/api/audit.js
/**
 * Appels API pour la consultation et la vérification du journal d'audit (AUDITOR).
 */

import { request } from "./client.js";

export async function listAudit({ limit = 20, offset = 0, action = "", actor = "", from = "", to = "" } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  if (action.trim()) params.set("action", action.trim());
  if (actor.trim()) params.set("actor", actor.trim());
  if (from.trim()) params.set("from", from.trim());
  if (to.trim()) params.set("to", to.trim());

  return request(`/audit?${params.toString()}`, { method: "GET" });
}

export async function verifyAuditChain() {
  return request("/audit/verify", { method: "GET" });
}
