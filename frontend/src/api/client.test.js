// frontend/src/api/client.test.js
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { generateOperatorKeyPair } from "../crypto/keys.js";
import { clear, getAccessToken, setTokens } from "../state/session.js";
import { ApiError, request, signedRequest } from "./client.js";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

describe("API client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clear();
  });

  afterEach(() => {
    clear();
  });

  it("translates 422 acquisition errors into a normalized ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({
          error: "acquisition_failed",
          code: "FACE_BLURRY",
          message: "Image visage trop floue.",
        }),
      })
    );

    await expect(request("/verify", { method: "POST", body: {} })).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      error: "acquisition_failed",
      code: "FACE_BLURRY",
      message: "Image visage trop floue.",
    });
  });

  it("performs a single refresh on 401 and retries the original request once", async () => {
    const oldAccess = makeJwt({ sub: "op-1", role: "IDENTIFIER" });
    const newAccess = makeJwt({ sub: "op-1", role: "IDENTIFIER" });
    setTokens({ accessToken: oldAccess, refreshToken: "refresh-1" });

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Token expired" }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          access_token: newAccess,
          refresh_token: "refresh-2",
          token_type: "bearer",
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ status: "ok" }),
      });

    vi.stubGlobal("fetch", fetchMock);

    const data = await request("/subjects", { method: "GET" });
    expect(data).toEqual({ status: "ok" });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/auth\/refresh$/);
    expect(getAccessToken()).toBe(newAccess);
  });

  it("throws a dedicated 403 ApiError without triggering refresh", async () => {
    setTokens({
      accessToken: makeJwt({ sub: "op-1", role: "ENROLLER" }),
      refreshToken: "refresh-1",
    });

    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 403,
      json: async () => ({ detail: "Accès refusé." }),
    });
    vi.stubGlobal("fetch", fetchMock);

    let caught;
    try {
      await request("/audit", { method: "GET" });
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect(caught.status).toBe(403);
    expect(caught.error).toBe("forbidden");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("attaches X-Challenge-* headers and retries exactly once on 409 replay", async () => {
    const keyPair = await generateOperatorKeyPair();
    setTokens({
      accessToken: makeJwt({ sub: "op-1", role: "ADMIN" }),
      refreshToken: "refresh-1",
    });

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ nonce: "nonce-1" }),
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 409,
        json: async () => ({ detail: "Nonce déjà utilisé." }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ nonce: "nonce-2" }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ status: "revoked" }),
      });

    vi.stubGlobal("fetch", fetchMock);

    const res = await signedRequest("/subjects/SUBJ_001/revoke", {
      method: "POST",
      privateKey: keyPair.privateKey,
    });

    expect(res).toEqual({ status: "revoked" });
    expect(fetchMock).toHaveBeenCalledTimes(4);

    const firstHeaders = fetchMock.mock.calls[1][1].headers;
    const secondHeaders = fetchMock.mock.calls[3][1].headers;
    expect(firstHeaders["X-Challenge-Nonce"]).toBe("nonce-1");
    expect(secondHeaders["X-Challenge-Nonce"]).toBe("nonce-2");
    expect(secondHeaders["X-Challenge-Timestamp"]).toMatch(/^\d+$/);
    expect(typeof secondHeaders["X-Challenge-Signature"]).toBe("string");
  });
});
