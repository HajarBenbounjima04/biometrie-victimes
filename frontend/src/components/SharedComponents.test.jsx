// frontend/src/components/SharedComponents.test.jsx
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ErrorBanner from "./ErrorBanner.jsx";
import ImagePicker from "./ImagePicker.jsx";
import Spinner from "./Spinner.jsx";
import ZoneBadge from "./ZoneBadge.jsx";

describe("Shared UI components (T16.1)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders ZoneBadge per zone with human validation notice", () => {
    const { rerender } = render(<ZoneBadge zone="ACCEPT" />);
    expect(screen.getByText(/ACCEPT — Zone acceptée/i)).toBeInTheDocument();
    expect(screen.getByText(/Validation humaine requise/i)).toBeInTheDocument();

    rerender(<ZoneBadge zone="REVIEW" />);
    expect(screen.getByText(/REVIEW — Zone de revue/i)).toBeInTheDocument();
    expect(screen.getByText(/Validation humaine requise/i)).toBeInTheDocument();

    rerender(<ZoneBadge zone="REJECT" />);
    expect(screen.getByText(/REJECT — Zone rejetée/i)).toBeInTheDocument();
    expect(screen.queryByText(/Validation humaine requise/i)).not.toBeInTheDocument();
  });

  it("renders ErrorBanner with French message and advice for FACE_BLURRY", () => {
    render(
      <ErrorBanner
        error={{
          status: 422,
          error: "acquisition_failed",
          code: "FACE_BLURRY",
          message: "raw",
        }}
      />
    );

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(/trop floue/i);
    expect(alert).toHaveTextContent(/FACE_BLURRY/);
    expect(alert).toHaveTextContent(/Conseil :/i);
  });

  it("manages ImagePicker preview URL lifecycle and client-side size hint", () => {
    const createSpy = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:mock-preview");
    const revokeSpy = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
    const onChange = vi.fn();

    const file = new File(["img"], "face.jpg", { type: "image/jpeg" });
    const { rerender, unmount } = render(
      <ImagePicker id="face" label="Photo visage" file={file} onChange={onChange} maxSizeMb={1} />
    );

    expect(createSpy).toHaveBeenCalledWith(file);
    expect(screen.getByAltText(/Aperçu Photo visage/i)).toHaveAttribute("src", "blob:mock-preview");

    // Rejet côté client si taille > maxSizeMb
    const hugeFile = new File([new Uint8Array(2 * 1024 * 1024)], "huge.jpg", {
      type: "image/jpeg",
    });
    fireEvent.change(screen.getByLabelText(/Photo visage/i), { target: { files: [hugeFile] } });
    expect(screen.getByRole("alert")).toHaveTextContent(/trop volumineux/i);
    expect(onChange).toHaveBeenCalledWith(null);

    rerender(<ImagePicker id="face" label="Photo visage" file={null} onChange={onChange} />);
    unmount();
    expect(revokeSpy).toHaveBeenCalledWith("blob:mock-preview");
  });

  it("renders Spinner with accessible status role", () => {
    render(<Spinner label="Analyse en cours..." />);
    expect(screen.getByRole("status")).toHaveTextContent(/Analyse en cours\.\.\./i);
  });

  it("maps centralized 401/403/413/429 and network errors in ErrorBanner", () => {
    const { rerender } = render(<ErrorBanner error={{ status: 401 }} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/Session expirée/i);

    rerender(<ErrorBanner error={{ status: 403 }} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/Accès refusé/i);

    rerender(<ErrorBanner error={{ status: 413 }} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/trop volumineux/i);

    rerender(<ErrorBanner error={{ status: 429 }} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/Trop de tentatives/i);

    rerender(<ErrorBanner error={{ status: 0 }} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/Serveur inaccessible/i);
  });
});
