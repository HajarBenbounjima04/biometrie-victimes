// frontend/src/state/session.test.js
import { afterEach, describe, expect, it } from "vitest";
import { clear, getAccessToken, getRefreshToken, getSession, setTokens } from "./session.js";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

describe("session store (in-memory only)", () => {
  afterEach(() => {
    clear();
    localStorage.clear();
    sessionStorage.clear();
  });

  it("stores tokens in memory, decodes display claims, and never touches Web Storage", () => {
    const access = makeJwt({ sub: "op-42", role: "AUDITOR", degraded: true });
    setTokens({ accessToken: access, refreshToken: "ref-1" });

    expect(getAccessToken()).toBe(access);
    expect(getRefreshToken()).toBe("ref-1");
    expect(getSession()).toEqual({
      isAuthenticated: true,
      operator: { id: "op-42", role: "AUDITOR", degraded: true },
    });
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("clears tokens and operator info on clear()", () => {
    const access = makeJwt({ sub: "op-1", role: "ADMIN" });
    setTokens({ accessToken: access, refreshToken: "ref-1" });
    clear();

    expect(getAccessToken()).toBeNull();
    expect(getRefreshToken()).toBeNull();
    expect(getSession()).toEqual({ isAuthenticated: false, operator: null });
  });
});
