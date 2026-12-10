// frontend/src/pages/Enroll.test.jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client.js";
import { clear, setTokens } from "../state/session.js";
import Enroll from "./Enroll.jsx";

function makeJwt(payload) {
  const b64 = (obj) =>
    btoa(JSON.stringify(obj)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64({ alg: "HS256", typ: "JWT" })}.${b64(payload)}.sig`;
}

describe("Enroll page (T16.2)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview");
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
    clear();
    setTokens({
      accessToken: makeJwt({ sub: "op-enr", role: "ENROLLER", degraded: false }),
      refreshToken: "ref-1",
    });
  });

  afterEach(() => {
    clear();
  });

  it("enrolls subject, displays pseudonym, and clears file inputs", async () => {
    const signedSpy = vi.spyOn(client, "signedRequest").mockResolvedValue({
      pseudonym: "SUBJ_777",
      modality: "multimodal",
      version: 1,
      quality: { face: "ok" },
    });

    render(<Enroll />);

    const faceInput = screen.getByLabelText(/Photo visage/i);
    const fingerInput = screen.getByLabelText(/Image empreinte/i);
    fireEvent.change(faceInput, {
      target: { files: [new File(["f"], "face.jpg", { type: "image/jpeg" })] },
    });
    fireEvent.change(fingerInput, {
      target: { files: [new File(["p"], "finger.tif", { type: "image/tiff" })] },
    });

    fireEvent.click(screen.getByRole("button", { name: /Enrôler/i }));

    await waitFor(() => {
      expect(screen.getByText(/SUBJ_777/)).toBeInTheDocument();
    });
    expect(signedSpy).toHaveBeenCalledWith(
      "/subjects/",
      expect.objectContaining({ method: "POST" })
    );
    expect(faceInput.value).toBe("");
    expect(fingerInput.value).toBe("");
  });

  it("displays French ErrorBanner on FACE_BLURRY", async () => {
    vi.spyOn(client, "signedRequest").mockRejectedValue(
      new client.ApiError(422, {
        error: "acquisition_failed",
        code: "FACE_BLURRY",
        message: "blurry",
      })
    );

    render(<Enroll />);
    fireEvent.change(screen.getByLabelText(/Photo visage/i), {
      target: { files: [new File(["f"], "face.jpg", { type: "image/jpeg" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: /Enrôler/i }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/trop floue/i);
    expect(alert).toHaveTextContent(/FACE_BLURRY/);
  });

  it("disables enrollment form in degraded mode", () => {
    setTokens({
      accessToken: makeJwt({ sub: "op-enr", role: "ENROLLER", degraded: true }),
      refreshToken: "ref-1",
    });

    render(<Enroll />);
    expect(screen.getByRole("status")).toHaveTextContent(/Enrôlement désactivé/i);
    expect(screen.getByRole("button", { name: /Enrôler/i })).toBeDisabled();
  });
});
