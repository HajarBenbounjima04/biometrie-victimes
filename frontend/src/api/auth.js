// frontend/src/api/auth.js
/**
 * Appels d'authentification (étape 1 mot de passe, étape 2 TOTP, déconnexion).
 */

import { clear as clearSession, getRefreshToken, setTokens } from "../state/session.js";
import { request } from "./client.js";

export async function loginStep1(username, password) {
  return request("/auth/login", {
    method: "POST",
    skipAuth: true,
    body: { username, password },
  });
}

export async function verifyTotpStep2(preToken, code) {
  const data = await request("/auth/totp", {
    method: "POST",
    skipAuth: true,
    body: { pre_token: preToken, code },
  });
  setTokens({
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
  });
  return data;
}

export async function logout() {
  const refreshToken = getRefreshToken();
  try {
    if (refreshToken) {
      await request("/auth/logout", {
        method: "POST",
        retryOn401: false,
        body: { refresh_token: refreshToken },
      });
    }
  } catch {
    // La session locale est toujours nettoyée même si le serveur est injoignable.
  } finally {
    clearSession();
  }
}
