# backend/app/biometrics/face/errors.py
"""Erreurs du module visage.

Le client ne reçoit JAMAIS le détail (RG-07, F-19) : l'API renvoie ``public_message``.
``code`` et ``detail`` sont destinés au journal d'audit uniquement.
"""

PUBLIC_MESSAGE = "Image non exploitable. Veuillez réacquérir l'image."

NO_FACE = "NO_FACE"
MULTIPLE_FACES = "MULTIPLE_FACES"
FACE_TOO_SMALL = "FACE_TOO_SMALL"
IMAGE_BLURRY = "IMAGE_BLURRY"
INVALID_IMAGE = "INVALID_IMAGE"
MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
INVALID_EMBEDDING = "INVALID_EMBEDDING"


class FaceError(Exception):
    """Échec d'acquisition ou de traitement d'une image de visage."""

    public_message = PUBLIC_MESSAGE

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail
