// frontend/src/components/ProtectedRoute.test.jsx
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import App from "../App.jsx";
import { clear, setTokens } from "../state/session.js";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

describe("ProtectedRoute & Layout", () => {
  afterEach(() => {
    clear();
  });

  it("redirects anonymous users to /login", () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>
    );

    expect(screen.getByRole("heading", { name: /Connexion opérateur/i })).toBeInTheDocument();
  });

  it("redirects unauthorized role to 403 Forbidden", () => {
    setTokens({
      accessToken: makeJwt({ sub: "op-2", role: "ENROLLER", degraded: false }),
      refreshToken: "ref-2",
    });

    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <App />
      </MemoryRouter>
    );

    expect(screen.getByRole("heading", { name: /403 — Accès refusé/i })).toBeInTheDocument();
  });

  it("allows authorized role and shows degraded banner when degraded is true", () => {
    setTokens({
      accessToken: makeJwt({ sub: "op-1", role: "ADMIN", degraded: true }),
      refreshToken: "ref-1",
    });

    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <App />
      </MemoryRouter>
    );

    expect(screen.getByRole("heading", { name: /Administration/i })).toBeInTheDocument();
    expect(
      screen.getByText(/Mode dégradé actif : les opérations d'écriture sont désactivées\./i)
    ).toBeInTheDocument();
  });
});
