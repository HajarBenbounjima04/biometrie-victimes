// frontend/src/state/session.js
/**
 * Gestion de session strictement en mémoire (aucun localStorage / sessionStorage).
 * Le décodage du JWT sert uniquement à l'affichage UI ; la sécurité reste côté serveur.
 */

let sessionState = {
  accessToken: null,
  refreshToken: null,
  operator: null,
};

const listeners = new Set();

function notify() {
  for (const listener of listeners) {
    listener(getSession());
  }
}

export function decodeJwtPayload(token) {
  if (!token || typeof token !== "string") return null;
  const parts = token.split(".");
  if (parts.length !== 3) return null;

  try {
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    const json = atob(padded);
    return JSON.parse(json);
  } catch {
    return null;
  }
}

export function setTokens({ accessToken, refreshToken }) {
  const payload = decodeJwtPayload(accessToken);
  sessionState = {
    accessToken: accessToken || null,
    refreshToken: refreshToken ?? sessionState.refreshToken,
    operator: payload
      ? {
          id: payload.sub ?? null,
          role: payload.role ?? null,
          degraded: Boolean(payload.degraded),
        }
      : null,
  };
  notify();
}

export function getAccessToken() {
  return sessionState.accessToken;
}

export function getRefreshToken() {
  return sessionState.refreshToken;
}

export function getSession() {
  return {
    isAuthenticated: Boolean(sessionState.accessToken),
    operator: sessionState.operator ? { ...sessionState.operator } : null,
  };
}

export function clear() {
  sessionState = {
    accessToken: null,
    refreshToken: null,
    operator: null,
  };
  notify();
}

export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
