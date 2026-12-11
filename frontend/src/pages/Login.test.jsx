// frontend/src/pages/Login.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App.jsx";
import { clear, getAccessToken } from "../state/session.js";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

describe("Login page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clear();
  });

  afterEach(() => {
    clear();
  });

  it("completes nominal 2-step login and clears password from input", async () => {
    const accessToken = makeJwt({ sub: "op-1", role: "ENROLLER", degraded: false });
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ status: "totp_required", pre_token: "pre-123" }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          access_token: accessToken,
          refresh_token: "ref-123",
          token_type: "bearer",
        }),
      });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>
    );

    const passwordInput = screen.getByLabelText(/Mot de passe/i);
    fireEvent.change(screen.getByLabelText(/Identifiant/i), { target: { value: "alice" } });
    fireEvent.change(passwordInput, { target: { value: "s3cret!" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuer/i }));

    expect(passwordInput.value).toBe("");

    await screen.findByLabelText(/Code TOTP/i);
    fireEvent.change(screen.getByLabelText(/Code TOTP/i), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: /Se connecter/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Tableau de bord/i })).toBeInTheDocument();
    });
    expect(getAccessToken()).toBe(accessToken);
  });

  it("displays a generic error on 401 failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Identifiants invalides." }),
      })
    );

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/Identifiant/i), { target: { value: "unknown" } });
    fireEvent.change(screen.getByLabelText(/Mot de passe/i), { target: { value: "bad" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuer/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Identifiants invalides.");
  });

  it("displays rate-limit message on 429", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 429,
        json: async () => ({ detail: "Rate limit exceeded" }),
      })
    );

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/Identifiant/i), { target: { value: "alice" } });
    fireEvent.change(screen.getByLabelText(/Mot de passe/i), { target: { value: "pass" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuer/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /Trop de tentatives\. Réessayez dans un instant\./i
    );
  });
});
