// frontend/src/pages/Audit.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client.js";
import Audit from "./Audit.jsx";

describe("Audit page (T16.6)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("lists audit entries, filters, and displays OK or broken chain entry ID", async () => {
    const reqSpy = vi
      .spyOn(client, "request")
      .mockResolvedValueOnce({
        items: [
          {
            id: 1,
            ts: "2026-12-10T01:00:00Z",
            actor: "op-1",
            action: "LOGIN_SUCCESS",
            target: null,
            result: "success",
            details: { method: "totp" },
          },
        ],
        total: 1,
      })
      .mockResolvedValueOnce({
        ok: true,
        checked: 1,
        first_bad_id: null,
        reason: null,
      })
      .mockResolvedValueOnce({
        ok: false,
        checked: 1,
        first_bad_id: 2,
        reason: "hash_mismatch",
      });

    render(<Audit />);

    await screen.findByText("LOGIN_SUCCESS");
    expect(reqSpy).toHaveBeenCalledWith(
      expect.stringContaining("/audit?limit=20&offset=0"),
      { method: "GET" }
    );

    fireEvent.click(screen.getByRole("button", { name: /Vérifier la chaîne/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Chaîne valide \(OK\)/i);
    });

    fireEvent.click(screen.getByRole("button", { name: /Vérifier la chaîne/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        /Rupture détectée à l'entrée n° 2/i
      );
    });
  });
});
