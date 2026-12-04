"""Types de gabarit d'empreinte, sans stockage ni chiffrement."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Minutia:
    x: int
    y: int
    angle: float
    kind: str


@dataclass(frozen=True)
class FingerprintTemplate:
    version: int
    minutiae: tuple[Minutia, ...]
    width: int
    height: int
