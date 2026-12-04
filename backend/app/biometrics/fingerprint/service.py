"""Interface publique empreintes : octets d'image <-> gabarits, sans API ni stockage."""

from .features import extract_features
from .io import decode_image
from .matcher import match_score
from .preprocess import preprocess
from .template import TEMPLATE_VERSION, FingerprintTemplate
from .template import deserialize_template as _deserialize_template
from .template import serialize_template as _serialize_template


def extract_template(image: bytes) -> FingerprintTemplate:
    decoded = decode_image(image)
    processed = preprocess(decoded)
    keypoints_xy, descriptors = extract_features(processed)
    height, width = processed.shape
    return FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=keypoints_xy,
        descriptors=descriptors,
        width=width,
        height=height,
    )


def compare(a: FingerprintTemplate, b: FingerprintTemplate) -> float:
    return match_score(a, b)


def compare_many(
    probe: FingerprintTemplate, refs: list[FingerprintTemplate]
) -> list[float]:
    return [compare(probe, reference) for reference in refs]


def serialize_template(t: FingerprintTemplate) -> bytes:
    return _serialize_template(t)


def deserialize_template(data: bytes) -> FingerprintTemplate:
    return _deserialize_template(data)
