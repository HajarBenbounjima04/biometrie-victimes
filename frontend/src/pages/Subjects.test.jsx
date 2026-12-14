// frontend/src/pages/Subjects.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client.js";
import { clear, setTokens } from "../state/session.js";
import Subjects from "./Subjects.jsx";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

function login(role, degraded = false) {
  clear();
  setTokens({
    accessToken: makeJwt({ sub: `op-${role}`, role, degraded }),
    refreshToken: "ref-1",
  });
}

const LIST = {
  items: [{ pseudonym: "P-ALPHA", status: "active", created_at: "2026-12-10T10:00:00" }],
  total: 1,
  limit: 10,
  offset: 0,
};
const DETAIL = {
  pseudonym: "P-ALPHA",
  status: "active",
  created_at: "2026-12-10T10:00:00",
  templates: [{ modality: "face", version: 1, status: "active" }],
};

function mockRequest(detail = DETAIL) {
  return vi.spyOn(client, "request").mockImplementation(async (path) => {
    if (path.startsWith("/subjects?")) return LIST;
    if (path === "/subjects/P-ALPHA") return detail;
    throw new Error(`unexpected path ${path}`);
  });
}

describe("Subjects page", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => clear());

  it("lists subjects without identity data and shows template versions on details", async () => {
    login("AUDITOR");
    mockRequest();
    render(<Subjects />);

    expect(await screen.findByText("P-ALPHA")).toBeInTheDocument();
    expect(screen.getByText(/1 sujet\(s\)/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Détails" }));
    expect(await screen.findByText("Dossier P-ALPHA")).toBeInTheDocument();
    expect(screen.getByText("face")).toBeInTheDocument();
    // un auditeur ne peut pas modifier un dossier
    expect(screen.queryByText("Mettre à jour le gabarit")).not.toBeInTheDocument();
  });

  it("lets an enroller upload a new version through a signed PUT", async () => {
    login("ENROLLER");
    mockRequest();
    const signed = vi.spyOn(client, "signedRequest").mockResolvedValue({ version: 2 });
    render(<Subjects />);

    fireEvent.click(await screen.findByRole("button", { name: "Détails" }));
    const input = await screen.findByLabelText("Nouvelle photo visage");
    const file = new File(["x"], "face.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer une nouvelle version" }));

    await waitFor(() => expect(signed).toHaveBeenCalledTimes(1));
    expect(signed.mock.calls[0][0]).toBe("/subjects/P-ALPHA");
    expect(signed.mock.calls[0][1].method).toBe("PUT");
    expect(await screen.findByText(/version 2/)).toBeInTheDocument();
  });

  it("requires at least one image before updating", async () => {
    login("ENROLLER");
    mockRequest();
    const signed = vi.spyOn(client, "signedRequest");
    render(<Subjects />);

    fireEvent.click(await screen.findByRole("button", { name: "Détails" }));
    fireEvent.click(await screen.findByRole("button", { name: "Enregistrer une nouvelle version" }));

    expect(await screen.findByText(/au moins une image/)).toBeInTheDocument();
    expect(signed).not.toHaveBeenCalled();
  });

  it("hides the update form for revoked subjects", async () => {
    login("ENROLLER");
    mockRequest({ ...DETAIL, status: "revoked" });
    render(<Subjects />);

    fireEvent.click(await screen.findByRole("button", { name: "Détails" }));
    await screen.findByText("Dossier P-ALPHA");
    expect(screen.queryByText("Mettre à jour le gabarit")).not.toBeInTheDocument();
  });
});
