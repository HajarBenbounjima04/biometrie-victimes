# backend/app/biometrics/errors.py
"""Erreurs partagées par les modules biométriques (visage : M2, empreinte : M3).

Contrat avec l'API (T13.1) :
- ``AcquisitionError`` -> HTTP 422 ``{"error": "acquisition_failed", "code": <code>, "message": <texte>}``
  où le texte lisible vient d'une TABLE de messages français indexée par ``code``.
  L'attribut ``message`` est un détail technique destiné au JOURNAL : ne jamais le renvoyer au client.
- ``ModelUnavailableError`` -> HTTP 503 générique (modèle absent ou illisible).
- ``TemplateError`` -> HTTP 500 générique + journal (gabarit stocké corrompu : ce n'est pas la
  faute de l'utilisateur).
"""

# Codes visage (M2)
FACE_DECODE_ERROR = "FACE_DECODE_ERROR"
FACE_TOO_LARGE = "FACE_TOO_LARGE"
FACE_TOO_SMALL = "FACE_TOO_SMALL"
FACE_NONE = "FACE_NONE"
FACE_MULTIPLE = "FACE_MULTIPLE"
FACE_BLURRY = "FACE_BLURRY"
FACE_LOW_CONFIDENCE = "FACE_LOW_CONFIDENCE"

FACE_ACQUISITION_CODES = frozenset(
    {
        FACE_DECODE_ERROR,
        FACE_TOO_LARGE,
        FACE_TOO_SMALL,
        FACE_NONE,
        FACE_MULTIPLE,
        FACE_BLURRY,
        FACE_LOW_CONFIDENCE,
    }
)

# Codes de requête de comparaison (API, T15)
PROBE_MISSING = "PROBE_MISSING"
NO_COMPARABLE_TEMPLATE = "NO_COMPARABLE_TEMPLATE"

# Codes techniques (pas des erreurs d'acquisition)
FACE_MODEL_UNAVAILABLE = "FACE_MODEL_UNAVAILABLE"
FACE_TEMPLATE_INVALID = "FACE_TEMPLATE_INVALID"


class AcquisitionError(Exception):
    """L'image fournie n'est pas exploitable : l'utilisateur doit refaire l'acquisition."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.message = message


class ModelUnavailableError(Exception):
    """Le modèle biométrique ne peut pas être chargé (poids absents, bibliothèque manquante)."""

    def __init__(self, message: str = "") -> None:
        super().__init__(FACE_MODEL_UNAVAILABLE)
        self.code = FACE_MODEL_UNAVAILABLE
        self.message = message


class TemplateError(Exception):
    """Un gabarit (sérialisé ou calculé) est invalide : format, dimension, valeurs ou norme."""

    def __init__(self, message: str = "") -> None:
        super().__init__(FACE_TEMPLATE_INVALID)
        self.code = FACE_TEMPLATE_INVALID
        self.message = message
