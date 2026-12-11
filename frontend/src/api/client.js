// frontend/src/api/client.js
/**
 * Client HTTP central : base VITE_API_URL, jeton Bearer en mémoire,
 * timeout via AbortController, normalisation des erreurs et rafraîchissement unique sur 401.
 */

import { signChallenge } from "../crypto/sign.js";
import {
  clear as clearSession,
  getAccessToken,
  getRefreshToken,
  setTokens,
} from "../state/session.js";
import { mockFetch } from "./mock.js";

const DEFAULT_TIMEOUT_MS = 15000;
const NO_REFRESH_PATHS = new Set(["/auth/login", "/auth/totp", "/auth/refresh"]);

let inflightRefresh = null;

export class ApiError extends Error {
  constructor(status, { error = "api_error", code = "UNKNOWN_ERROR", message = "Erreur inattendue." } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.error = error;
    this.code = code;
  }
}

export function normalizeError(status, payload) {
  if (payload && typeof payload === "object") {
    if (typeof payload.error === "string" || typeof payload.code === "string") {
      return new ApiError(status, {
        error: payload.error || "api_error",
        code: payload.code || `HTTP_${status}`,
        message: payload.message || "Requête refusée.",
      });
    }
    if (typeof payload.detail === "string") {
      return new ApiError(status, {
        error: status === 403 ? "forbidden" : status === 401 ? "unauthorized" : "http_error",
        code: `HTTP_${status}`,
        message: payload.detail,
      });
    }
  }
  return new ApiError(status, {
    error: "http_error",
    code: `HTTP_${status}`,
    message: `Erreur HTTP ${status}`,
  });
}

function getBaseUrl() {
  return (import.meta.env.VITE_API_URL || "/api").replace(/\/+$/, "");
}

function isMockEnabled() {
  return import.meta.env.VITE_MOCK === "true";
}

async function performFetch(path, fetchOptions, timeoutMs) {
  if (isMockEnabled()) {
    return mockFetch(path, fetchOptions);
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    return await fetch(`${getBaseUrl()}${normalizedPath}`, {
      ...fetchOptions,
      signal: controller.signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw new ApiError(408, {
        error: "timeout",
        code: "REQUEST_TIMEOUT",
        message: "Délai d'attente dépassé.",
      });
    }
    throw new ApiError(0, {
      error: "network_error",
      code: "NETWORK_UNAVAILABLE",
      message: "Serveur inaccessible. Vérifiez votre connexion.",
    });
  } finally {
    clearTimeout(timer);
  }
}

async function refreshAccessToken(timeoutMs) {
  if (inflightRefresh) {
    return inflightRefresh;
  }

  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    throw new ApiError(401, {
      error: "unauthorized",
      code: "NO_REFRESH_TOKEN",
      message: "Session expirée. Veuillez vous reconnecter.",
    });
  }

  inflightRefresh = (async () => {
    const res = await performFetch(
      "/auth/refresh",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      },
      timeoutMs
    );

    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }

    if (!res.ok) {
      clearSession();
      throw normalizeError(res.status, data);
    }

    setTokens({
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
    });
    return data.access_token;
  })().finally(() => {
    inflightRefresh = null;
  });

  return inflightRefresh;
}

export async function request(path, options = {}) {
  const {
    timeoutMs = DEFAULT_TIMEOUT_MS,
    skipAuth = false,
    retryOn401 = true,
    headers: customHeaders = {},
    body,
    ...rest
  } = options;

  const headers = { ...customHeaders };
  if (!(body instanceof FormData) && body !== undefined && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const accessToken = getAccessToken();
  if (!skipAuth && accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  const fetchOptions = {
    ...rest,
    headers,
    body: body !== undefined && !(body instanceof FormData) && typeof body !== "string"
      ? JSON.stringify(body)
      : body,
  };

  const res = await performFetch(path, fetchOptions, timeoutMs);

  if (res.status === 401 && retryOn401 && !NO_REFRESH_PATHS.has(path) && getRefreshToken()) {
    await refreshAccessToken(timeoutMs);
    return request(path, { ...options, retryOn401: false });
  }

  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    throw normalizeError(res.status, data);
  }

  return data;
}

export async function signedRequest(path, options = {}) {
  const {
    retryOnChallenge = true,
    privateKey = null,
    headers: customHeaders = {},
    ...rest
  } = options;

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const method = (rest.method || "GET").toUpperCase();

  async function attempt(retryAllowed) {
    const challenge = await request("/auth/challenge", {
      method: "GET",
      timeoutMs: rest.timeoutMs,
    });
    const nonce = challenge?.nonce;
    if (!nonce) {
      throw new ApiError(500, {
        error: "challenge_error",
        code: "MISSING_NONCE",
        message: "Défi cryptographique invalide reçu du serveur.",
      });
    }

    const timestamp = String(Math.floor(Date.now() / 1000));
    const signature = await signChallenge(
      nonce,
      timestamp,
      method,
      normalizedPath,
      privateKey
    );

    try {
      return await request(normalizedPath, {
        ...rest,
        method,
        headers: {
          ...customHeaders,
          "X-Challenge-Nonce": nonce,
          "X-Challenge-Timestamp": timestamp,
          "X-Challenge-Signature": signature,
        },
      });
    } catch (err) {
      if (retryAllowed && (err?.status === 409 || err?.status === 401)) {
        return attempt(false);
      }
      throw err;
    }
  }

  return attempt(retryOnChallenge);
}
