"""Validation des fichiers reçus par l'API (lecture bornée, aucune écriture disque)."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import File, UploadFile

from app.biometrics.errors import FACE_DECODE_ERROR, FACE_TOO_LARGE, AcquisitionError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 Mo, comme le décodeur d'image
_CHUNK = 64 * 1024


async def read_upload(
    file: UploadFile,
    max_bytes: int = MAX_UPLOAD_BYTES,
    too_large_code: str = FACE_TOO_LARGE,
    empty_code: str = FACE_DECODE_ERROR,
) -> bytes:
    """Lit le fichier par blocs et s'arrête dès que la limite est dépassée.

    Le type MIME annoncé par le client n'est pas utilisé : la signature (JPEG/PNG)
    est vérifiée par le décodeur (``decode_image``).
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise AcquisitionError(too_large_code, f"upload exceeds {max_bytes} bytes")
        chunks.append(chunk)
    if total == 0:
        raise AcquisitionError(empty_code, "empty upload")
    return b"".join(chunks)


@dataclass(frozen=True)
class ProbeFiles:
    face: UploadFile | None
    fingerprint: UploadFile | None


def probe_files(
    face: Annotated[UploadFile | None, File(description="Photo du visage")] = None,
    fingerprint: Annotated[UploadFile | None, File(description="Image d'empreinte")] = None,
    image: Annotated[UploadFile | None, File(description="Alias de `face` (client existant)")] = None,
    finger: Annotated[UploadFile | None, File(description="Alias de `fingerprint` (client existant)")] = None,
) -> ProbeFiles:
    """Dépendance commune : champs canoniques `face`/`fingerprint`, alias `image`/`finger` du frontend."""
    return ProbeFiles(face=face or image, fingerprint=fingerprint or finger)
