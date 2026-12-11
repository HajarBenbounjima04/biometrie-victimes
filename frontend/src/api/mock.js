// frontend/src/api/mock.js
/**
 * Mode simulé pour le développement avant intégration complète du backend.
 * Activé uniquement lorsque VITE_MOCK=true (jamais en production).
 */

function encodeBase64Url(obj) {
  const json = JSON.stringify(obj);
  return btoa(json).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function makeMockJwt({ sub = "op-mock-1", role = "ADMIN", degraded = false } = {}) {
  const header = encodeBase64Url({ alg: "HS256", typ: "JWT" });
  const payload = encodeBase64Url({ sub, role, degraded, type: "access" });
  return `${header}.${payload}.mock-signature`;
}

function mockResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    async json() {
      return body;
    },
  };
}

export async function mockFetch(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  let body = null;
  if (typeof options.body === "string") {
    try {
      body = JSON.parse(options.body);
    } catch {
      body = null;
    }
  }

  if (method === "POST" && path === "/auth/login") {
    if (body?.username === "ratelimit") {
      return mockResponse(429, {
        error: "rate_limited",
        code: "TOO_MANY_REQUESTS",
        message: "Trop de tentatives. Réessayez dans un instant.",
      });
    }
    if (!body?.username || body?.password === "wrong") {
      return mockResponse(401, {
        error: "unauthorized",
        code: "INVALID_CREDENTIALS",
        message: "Identifiants invalides.",
      });
    }
    return mockResponse(200, {
      status: "totp_required",
      pre_token: "mock-pre-token",
    });
  }

  if (method === "POST" && path === "/auth/totp") {
    if (body?.code === "000000") {
      return mockResponse(401, {
        error: "unauthorized",
        code: "INVALID_TOTP",
        message: "Code TOTP invalide ou déjà utilisé.",
      });
    }
    return mockResponse(200, {
      access_token: makeMockJwt(),
      refresh_token: "mock-refresh-token",
      token_type: "bearer",
    });
  }

  if (method === "POST" && path === "/auth/refresh") {
    return mockResponse(200, {
      access_token: makeMockJwt(),
      refresh_token: "mock-refresh-token-2",
      token_type: "bearer",
    });
  }

  if (method === "POST" && path === "/auth/logout") {
    return mockResponse(200, { status: "logged_out" });
  }

  if (method === "GET" && path === "/auth/challenge") {
    return mockResponse(200, { nonce: "mock-nonce-123456" });
  }

  if (method === "POST" && /^\/operators\/[^/]+\/pubkey$/.test(path)) {
    return mockResponse(200, {
      status: "success",
      message: "Clé publique enregistrée.",
    });
  }

  if (method === "POST" && path === "/subjects/") {
    return mockResponse(201, {
      pseudonym: "SUBJ_MOCK_001",
      modality: "multimodal",
      version: 1,
      quality: { face: "ok", finger: "ok" },
    });
  }

  if (method === "POST" && path === "/verify") {
    return mockResponse(200, {
      decision_id: "dec-verify-1",
      mode: "multimodal",
      zone: "ACCEPT",
      face_score: 0.91,
      finger_score: 0.87,
      fused_score: 0.89,
    });
  }

  if (method === "POST" && path === "/identify") {
    return mockResponse(200, {
      candidates: [
        {
          rank: 1,
          decision_id: "dec-id-1",
          pseudonym: "SUBJ_MOCK_001",
          zone: "REVIEW",
          ambiguous: true,
          face_score: 0.78,
          finger_score: 0.74,
          fused_score: 0.76,
        },
      ],
    });
  }

  if (method === "POST" && /^\/decisions\/[^/]+\/validate$/.test(path)) {
    return mockResponse(200, { status: "validated" });
  }

  return mockResponse(404, {
    error: "not_found",
    code: "MOCK_ROUTE_NOT_FOUND",
    message: `Route simulée non définie : ${method} ${path}`,
  });
}
