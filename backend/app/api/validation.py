"""Validation des fichiers reçus par l'API (lecture bornée, aucune écriture disque)."""

from fastapi import UploadFile

from app.biometrics.errors import FACE_DECODE_ERROR, FACE_TOO_LARGE, AcquisitionError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 Mo, comme le décodeur d'image
_CHUNK = 64 * 1024


async def read_upload(file: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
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
            raise AcquisitionError(FACE_TOO_LARGE, f"upload exceeds {max_bytes} bytes")
        chunks.append(chunk)
    if total == 0:
        raise AcquisitionError(FACE_DECODE_ERROR, "empty upload")
    return b"".join(chunks)
