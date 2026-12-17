// frontend/src/pages/Identify.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client.js";
import Identify from "./Identify.jsx";

function pickFace() {
  fireEvent.change(screen.getByLabelText(/Photo visage/i), {
    target: { files: [new File(["f"], "face.jpg", { type: "image/jpeg" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: /Identifier \(1:N\)/i }));
}

describe("Identify page (T16.4)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview");
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
  });

  it("shows ranked candidates with per-modality scores and validates one candidate", async () => {
    // Contrat API : query_id au niveau global, decision_id PAR candidat.
    const signedSpy = vi
      .spyOn(client, "signedRequest")
      .mockResolvedValueOnce({
        query_id: "q-1",
        zone: "REVIEW",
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
      .mockResolvedValueOnce({ decision_id: "dec-1", outcome: "CONFIRMED" });

    render(<Identify />);
    expect(screen.getByRole("note")).toHaveTextContent(
      /Aide au tri\. Une personne doit valider\. Confirmer par les méthodes de référence\./i
    );

    pickFace();

    expect(await screen.findByText(/Rang 1 — SUBJ_A/)).toBeInTheDocument();
    expect(screen.getByText(/Rang 2 — SUBJ_B/)).toBeInTheDocument();
    expect(screen.getByText(/Ambigu/i)).toBeInTheDocument();
    expect(screen.getByText(/0\.78/)).toBeInTheDocument();

    fireEvent.change(screen.getAllByLabelText(/Commentaire/i)[0], {
      target: { value: "Vérifié" },
    });
    fireEvent.click(screen.getAllByRole("button", { name: /Confirmer/i })[0]);

    await waitFor(() => {
      expect(signedSpy).toHaveBeenNthCalledWith(2, "/decisions/dec-1/validate", {
        method: "POST",
        body: { outcome: "CONFIRMED", comment: "Vérifié" },
      });
    });
    // Le second candidat reste à valider séparément.
    expect(screen.getAllByRole("button", { name: /Confirmer/i })).toHaveLength(1);
  });

  it("offers no validation when the search returns no candidate", async () => {
    vi.spyOn(client, "signedRequest").mockResolvedValueOnce({
      query_id: "q-empty",
      zone: "REJECT",
      candidates: [],
    });

    render(<Identify />);
    pickFace();

    expect(await screen.findByText(/Aucun candidat/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Confirmer|Rejeter/i })).not.toBeInTheDocument();
  });
});
