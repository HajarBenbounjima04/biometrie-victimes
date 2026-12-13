// frontend/src/pages/Verify.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client.js";
import Verify from "./Verify.jsx";

describe("Verify page (T16.3)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview");
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("displays 1:1 scores, zone, human notice, and submits validation", async () => {
    const signedSpy = vi
      .spyOn(client, "signedRequest")
      .mockResolvedValueOnce({
        decision_id: "dec-1",
        mode: "multimodal",
        zone: "ACCEPT",
        scores: { face: 0.92, fingerprint: 0.88 },
        fused_score: 0.9,
      })
      .mockResolvedValueOnce({ status: "validated" });

    render(<Verify />);

    fireEvent.change(screen.getByLabelText(/Pseudonyme du sujet/i), {
      target: { value: "SUBJ_001" },
    });
    fireEvent.change(screen.getByLabelText(/Photo visage/i), {
      target: { files: [new File(["f"], "face.jpg", { type: "image/jpeg" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: /Vérifier/i }));

    await waitFor(() => {
      expect(screen.getByText(/ACCEPT — Zone acceptée/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Score visage : 0\.92/)).toBeInTheDocument();
    expect(screen.getByText(/Une validation humaine est requise\./i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Valider la correspondance/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Décision enregistrée : CONFIRMED/i);
    });
    expect(signedSpy).toHaveBeenLastCalledWith("/decisions/dec-1/validate", {
      method: "POST",
      body: { outcome: "CONFIRMED" },
    });
  });
});
