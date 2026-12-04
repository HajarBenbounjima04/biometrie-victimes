"""Interface publique empreintes : octets d'image <-> gabarits, sans API ni stockage."""

from .template import FingerprintTemplate


def extract_template(image: bytes) -> FingerprintTemplate:
    raise NotImplementedError


def compare(a: FingerprintTemplate, b: FingerprintTemplate) -> float:
    raise NotImplementedError


def compare_many(
    probe: FingerprintTemplate, refs: list[FingerprintTemplate]
) -> list[float]:
    raise NotImplementedError


def serialize_template(t: FingerprintTemplate) -> bytes:
    raise NotImplementedError


def deserialize_template(data: bytes) -> FingerprintTemplate:
    raise NotImplementedError
