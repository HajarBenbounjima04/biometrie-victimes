// frontend/src/components/KeyActivation.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as idb from "../crypto/idb.js";
import * as keys from "../crypto/keys.js";
import { clear, setTokens } from "../state/session.js";
import KeyActivation from "./KeyActivation.jsx";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

describe("KeyActivation flow", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clear();
    setTokens({
      accessToken: makeJwt({ sub: "op-7", role: "ADMIN" }),
      refreshToken: "ref-7",
    });
  });

  it("generates keypair, registers SPKI public key, and stores pair on success", async () => {
    const fakePair = { privateKey: {}, publicKey: {} };
    vi.spyOn(idb, "loadKeyPair").mockResolvedValue(null);
    const saveSpy = vi.spyOn(idb, "saveKeyPair").mockResolvedValue();
    vi.spyOn(keys, "generateOperatorKeyPair").mockResolvedValue(fakePair);
    vi.spyOn(keys, "exportPublicKeySpkiB64").mockResolvedValue("MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQc=");

    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: "success", message: "Clé publique enregistrée." }),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<KeyActivation operatorId="op-7" />);
    fireEvent.click(screen.getByRole("button", { name: /Activer ma clé/i }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        /Clé cryptographique activée et enregistrée avec succès\./i
      );
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/operators\/op-7\/pubkey$/);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      pubkey_spki_b64: "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQc=",
    });
    expect(saveSpy).toHaveBeenCalledWith("op-7", fakePair);
  });

  it("shows clear error and does not save key when registration fails", async () => {
    vi.spyOn(idb, "loadKeyPair").mockResolvedValue(null);
    const saveSpy = vi.spyOn(idb, "saveKeyPair").mockResolvedValue();
    vi.spyOn(keys, "generateOperatorKeyPair").mockResolvedValue({
      privateKey: {},
      publicKey: {},
    });
    vi.spyOn(keys, "exportPublicKeySpkiB64").mockResolvedValue("SPKI_B64");

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 403,
        json: async () => ({ detail: "Droits insuffisants." }),
      })
    );

    render(<KeyActivation operatorId="op-7" />);
    fireEvent.click(screen.getByRole("button", { name: /Activer ma clé/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Droits insuffisants.");
    expect(saveSpy).not.toHaveBeenCalled();
  });
});

describe("KeyActivation without self-registration (IDENTIFIER)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clear();
  });

  it("keeps the private key local, never calls the API, and shows the public key", async () => {
    const fakePair = { privateKey: {}, publicKey: {} };
    vi.spyOn(idb, "loadKeyPair").mockResolvedValue(null);
    const saveSpy = vi.spyOn(idb, "saveKeyPair").mockResolvedValue();
    vi.spyOn(keys, "generateOperatorKeyPair").mockResolvedValue(fakePair);
    vi.spyOn(keys, "exportPublicKeySpkiB64").mockResolvedValue("PUBKEY_B64");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(<KeyActivation operatorId="op-9" selfRegister={false} />);
    fireEvent.click(screen.getByRole("button", { name: /Activer ma clé/i }));

    const box = await screen.findByLabelText(/Clé publique à transmettre/i);
    expect(box).toHaveValue("PUBKEY_B64");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(saveSpy).toHaveBeenCalledWith("op-9", fakePair);
  });
});
