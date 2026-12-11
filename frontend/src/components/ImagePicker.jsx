// frontend/src/components/ImagePicker.jsx
import { useEffect, useMemo, useRef, useState } from "react";

const DEFAULT_ACCEPT = "image/jpeg,image/png,image/tiff,image/bmp,.tif,.tiff,.bmp";
const ALLOWED_MIME_PREFIXES = ["image/"];
const ALLOWED_EXTS = new Set([".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"]);

function hasAllowedExtension(name = "") {
  const idx = name.lastIndexOf(".");
  if (idx === -1) return false;
  return ALLOWED_EXTS.has(name.slice(idx).toLowerCase());
}

export default function ImagePicker({
  id,
  label,
  file = null,
  onChange,
  accept = DEFAULT_ACCEPT,
  maxSizeMb = 5,
  disabled = false,
}) {
  const inputRef = useRef(null);
  const [hintError, setHintError] = useState("");

  const previewUrl = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);

  useEffect(() => {
    if (!file && inputRef.current) {
      inputRef.current.value = "";
    }
    if (!previewUrl) return undefined;

    return () => {
      URL.revokeObjectURL(previewUrl);
    };
  }, [file, previewUrl]);

  function handleFileChange(event) {
    const selected = event.target.files?.[0] ?? null;
    setHintError("");

    if (!selected) {
      onChange?.(null);
      return;
    }

    // Contrôle côté client uniquement à titre d'aide UX (la validation réelle reste côté serveur).
    const isImageMime = ALLOWED_MIME_PREFIXES.some((p) => selected.type?.startsWith(p));
    if (!isImageMime && !hasAllowedExtension(selected.name)) {
      setHintError("Format non reconnu : choisissez une image JPEG, PNG, BMP ou TIFF.");
      event.target.value = "";
      onChange?.(null);
      return;
    }

    const maxBytes = maxSizeMb * 1024 * 1024;
    if (selected.size > maxBytes) {
      setHintError(`Fichier trop volumineux (max ${maxSizeMb} Mo).`);
      event.target.value = "";
      onChange?.(null);
      return;
    }

    onChange?.(selected);
  }

  function handleClear() {
    setHintError("");
    if (inputRef.current) {
      inputRef.current.value = "";
    }
    onChange?.(null);
  }

  return (
    <div>
      <label htmlFor={id}>{label}</label>
      <div>
        <input
          ref={inputRef}
          id={id}
          type="file"
          accept={accept}
          disabled={disabled}
          onChange={handleFileChange}
        />
        {file && (
          <button type="button" onClick={handleClear} disabled={disabled}>
            Effacer
          </button>
        )}
      </div>

      {hintError && (
        <p role="alert" style={{ color: "#b91c1c" }}>
          {hintError}
        </p>
      )}

      {previewUrl && (
        <div style={{ marginTop: "0.5rem" }}>
          <img
            src={previewUrl}
            alt={`Aperçu ${label}`}
            style={{ maxWidth: "160px", maxHeight: "160px", objectFit: "contain" }}
          />
        </div>
      )}
    </div>
  );
}
