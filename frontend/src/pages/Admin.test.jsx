// frontend/src/pages/Admin.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client.js";
import { clear, setTokens } from "../state/session.js";
import Admin from "./Admin.jsx";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

describe("Admin page (T16.5 & T16.7)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clear();
    setTokens({
      accessToken: makeJwt({ sub: "op-admin", role: "ADMIN", degraded: false }),
      refreshToken: "ref-1",
    });
  });

  afterEach(() => {
    clear();
  });

  it("creates operator showing TOTP secret once and performs 2-step subject deletion", async () => {
    vi.spyOn(client, "request").mockImplementation(async (path) => {
      if (path.startsWith("/operators")) {
        return [{ id: "op-2", username: "bob", role: "ENROLLER", status: "ACTIVE" }];
      }
      if (path.startsWith("/subjects")) {
        return {
          items: [{ pseudonym: "SUBJ_101", status: "REVOKED" }],
          total: 1,
        };
      }
      return {};
    });

    const signedSpy = vi
      .spyOn(client, "signedRequest")
      .mockResolvedValueOnce({
        id: "op-3",
        username: "carol",
        role: "IDENTIFIER",
        totp_secret: "JBSWY3DPEHPK3PXP",
        totp_uri: "otpauth://totp/carol",
      })
      .mockResolvedValueOnce({ status: "deleted" });

    render(<Admin />);

    await screen.findByText("SUBJ_101");

    fireEvent.change(screen.getByLabelText(/Identifiant/i), { target: { value: "carol" } });
    fireEvent.change(screen.getByLabelText(/Mot de passe/i), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Créer l'opérateur/i }));

    await waitFor(() => {
      expect(screen.getByText("JBSWY3DPEHPK3PXP")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Masquer le secret/i }));
    expect(screen.queryByText("JBSWY3DPEHPK3PXP")).not.toBeInTheDocument();

    // Suppression en deux étapes
    fireEvent.click(screen.getByRole("button", { name: /^Supprimer$/i }));
    expect(screen.getByText(/Cette action est irréversible\./i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Confirmer la suppression/i }));

    await waitFor(() => {
      expect(signedSpy).toHaveBeenLastCalledWith("/subjects/SUBJ_101", { method: "DELETE" });
    });
  });

  it("hides write actions in degraded mode", async () => {
    setTokens({
      accessToken: makeJwt({ sub: "op-admin", role: "ADMIN", degraded: true }),
      refreshToken: "ref-1",
    });
    vi.spyOn(client, "request").mockResolvedValue([]);

    render(<Admin />);

    await waitFor(() => {
      expect(screen.getByText(/Mode dégradé actif/i)).toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: /Créer l'opérateur/i })).not.toBeInTheDocument();
  });

  it("lets the admin register a public key for an operator (not for auditors)", async () => {
    const requestSpy = vi.spyOn(client, "request").mockImplementation(async (path) => {
      if (path.startsWith("/operators/op-idf/pubkey")) return { status: "success" };
      if (path.startsWith("/operators")) {
        return [
          { id: "op-idf", username: "identifier1", role: "IDENTIFIER", status: "ACTIVE" },
          { id: "op-aud", username: "auditor1", role: "AUDITOR", status: "ACTIVE" },
        ];
      }
      return { items: [], total: 0 };
    });

    render(<Admin />);
    await screen.findByRole("option", { name: /identifier1/i });
    expect(screen.queryByRole("option", { name: /auditor1/i })).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/^Opérateur$/i), { target: { value: "op-idf" } });
    fireEvent.change(screen.getByLabelText(/Clé publique \(base64\)/i), {
      target: { value: "  MFkwEw==  " },
    });
    fireEvent.click(screen.getByRole("button", { name: /Enregistrer la clé/i }));

    await screen.findByText(/Clé publique enregistrée pour identifier1/i);
    const call = requestSpy.mock.calls.find(([p]) => p === "/operators/op-idf/pubkey");
    expect(call[1].method).toBe("POST");
    expect(call[1].body).toEqual({ pubkey_spki_b64: "MFkwEw==" });
  });
});
