// frontend/src/pages/Identify.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client.js";
import Identify from "./Identify.jsx";

describe("Identify page (T16.4)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview");
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => { });
  });

  it("displays ranked candidates and validates the shared identification decision", async () => {
    const signedSpy = vi
      .spyOn(client, "signedRequest")
      .mockResolvedValueOnce({
        candidates: [
          {
            rank: 1,
            decision_id: "dec-1",
            pseudonym: "SUBJ_A",
            zone: "REVIEW",
            ambiguous: true,
            face_score: 0.78,
            finger_score: 0.75,
            fused_score: 0.76,
          },
          {
            rank: 2,
            decision_id: "dec-2",
            pseudonym: "SUBJ_B",
            zone: "REJECT",
            ambiguous: false,
            face_score: 0.4,
            finger_score: 0.35,
            fused_score: 0.38,
          },
        ],
      })
      .mockResolvedValueOnce({ status: "validated" })
      .mockRejectedValueOnce(
        new client.ApiError(409, {
          error: "conflict",
          code: "ALREADY_VALIDATED",
          message: "Décision déjà validée.",
        })
      );

    render(<Identify />);

    expect(screen.getByRole("note")).toHaveTextContent(
      /Aide au tri\. Une personne doit valider\. Confirmer par les méthodes de référence\./i
    );

    fireEvent.change(screen.getByLabelText(/Photo visage/i), {
      target: { files: [new File(["f"], "face.jpg", { type: "image/jpeg" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: /Identifier \(1:N\)/i }));

    await waitFor(() => {
      expect(screen.getByText(/Rang 1 — SUBJ_A/)).toBeInTheDocument();
    });
    expect(screen.getByText(/Rang 2 — SUBJ_B/)).toBeInTheDocument();
    expect(screen.getByText(/Ambigu/i)).toBeInTheDocument();

    const commentInputs = screen.getAllByLabelText(/Commentaire/i);
    fireEvent.change(commentInputs[0], { target: { value: "Vérifié" } });
    fireEvent.click(screen.getAllByRole("button", { name: /Confirmer/i })[0]);

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Validation enregistrée : CONFIRMED/i);
    });
    expect(signedSpy).toHaveBeenNthCalledWith(2, "/decisions/dec-1/validate", {
      method: "POST",
      body: { outcome: "CONFIRMED" },
    });
    expect(screen.queryByRole("button", { name: /Rejeter/i })).not.toBeInTheDocument();
  });

  it("allows validation of an identification result with no candidates", async () => {
    const signedSpy = vi
      .spyOn(client, "signedRequest")
      .mockResolvedValueOnce({
        decision_id: "dec-empty",
        zone: "REJECT",
        candidates: [],
      })
      .mockResolvedValueOnce({ decision_id: "dec-empty", outcome: "REJECTED" });

    render(<Identify />);
    fireEvent.change(screen.getByLabelText(/Photo visage/i), {
      target: { files: [new File(["f"], "face.jpg", { type: "image/jpeg" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: /Identifier \(1:N\)/i }));

    expect(await screen.findByText(/Aucun candidat n'a été trouvé/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Rejeter/i }));

    await waitFor(() => {
      expect(signedSpy).toHaveBeenLastCalledWith("/decisions/dec-empty/validate", {
        method: "POST",
        body: { outcome: "REJECTED" },
      });
    });
  });
});
