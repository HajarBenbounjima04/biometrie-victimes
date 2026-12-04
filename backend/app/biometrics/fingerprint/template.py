"""Types de gabarit d'empreinte, sans stockage ni chiffrement."""

import json
import math
from dataclasses import dataclass, field

import numpy as np

from ..errors import TemplateError
from .features import MAX_FEATURES, SIFT_DESCRIPTOR_SIZE
from .io import MAX_SIDE, MIN_SIDE

TEMPLATE_VERSION = 1
MAX_SERIALIZED_BYTES = 1024 * 1024
_JSON_FIELDS = frozenset(
    {"v", "modality", "w", "h", "keypoints_xy", "descriptors"}
)
_FLOAT32_MAX = float(np.finfo(np.float32).max)


@dataclass(frozen=True)
class FingerprintTemplate:
    version: int
    keypoints_xy: np.ndarray = field(repr=False, compare=False)
    descriptors: np.ndarray = field(repr=False, compare=False)
    width: int
    height: int

    def __post_init__(self) -> None:
        keypoints_xy = np.asarray(self.keypoints_xy, dtype=np.float32)
        descriptors = np.asarray(self.descriptors, dtype=np.float32)

        if keypoints_xy.ndim != 2 or keypoints_xy.shape[1] != 2:
            raise ValueError("keypoints_xy must have shape (n, 2)")
        if descriptors.ndim != 2 or descriptors.shape[0] != keypoints_xy.shape[0]:
            raise ValueError("descriptors must have one row per keypoint")
        if descriptors.shape[1] != SIFT_DESCRIPTOR_SIZE:
            raise ValueError("descriptors must have the SIFT descriptor width")
        if not np.all(np.isfinite(keypoints_xy)) or not np.all(np.isfinite(descriptors)):
            raise ValueError("template features must contain only finite values")

        keypoints_xy = np.array(keypoints_xy, dtype=np.float32, copy=True)
        descriptors = np.array(descriptors, dtype=np.float32, copy=True)
        keypoints_xy.setflags(write=False)
        descriptors.setflags(write=False)
        object.__setattr__(self, "keypoints_xy", keypoints_xy)
        object.__setattr__(self, "descriptors", descriptors)


def _validate_template(template: FingerprintTemplate) -> None:
    if not isinstance(template, FingerprintTemplate):
        raise TemplateError("expected a fingerprint template")
    if type(template.version) is not int or template.version != TEMPLATE_VERSION:
        raise TemplateError("unsupported fingerprint template version")
    if (
        type(template.width) is not int
        or type(template.height) is not int
        or not MIN_SIDE <= template.width <= MAX_SIDE
        or not MIN_SIDE <= template.height <= MAX_SIDE
    ):
        raise TemplateError("invalid image dimensions")

    keypoints_xy = template.keypoints_xy
    descriptors = template.descriptors
    if (
        not isinstance(keypoints_xy, np.ndarray)
        or keypoints_xy.dtype != np.float32
        or keypoints_xy.ndim != 2
        or keypoints_xy.shape[1] != 2
    ):
        raise TemplateError("invalid keypoint array")
    if (
        not isinstance(descriptors, np.ndarray)
        or descriptors.dtype != np.float32
        or descriptors.ndim != 2
        or descriptors.shape[0] != keypoints_xy.shape[0]
        or descriptors.shape[1] != SIFT_DESCRIPTOR_SIZE
    ):
        raise TemplateError("invalid descriptor array")
    if keypoints_xy.shape[0] > MAX_FEATURES:
        raise TemplateError("too many fingerprint features")
    if not np.all(np.isfinite(keypoints_xy)) or not np.all(np.isfinite(descriptors)):
        raise TemplateError("template features must be finite")
    if (
        np.any(keypoints_xy[:, 0] < 0)
        or np.any(keypoints_xy[:, 0] >= template.width)
        or np.any(keypoints_xy[:, 1] < 0)
        or np.any(keypoints_xy[:, 1] >= template.height)
    ):
        raise TemplateError("keypoints are outside the image bounds")


def serialize_template(template: FingerprintTemplate) -> bytes:
    _validate_template(template)
    payload = {
        "v": TEMPLATE_VERSION,
        "modality": "fingerprint",
        "w": template.width,
        "h": template.height,
        "keypoints_xy": template.keypoints_xy.tolist(),
        "descriptors": template.descriptors.tolist(),
    }
    data = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(data) > MAX_SERIALIZED_BYTES:
        raise TemplateError("serialized fingerprint template exceeds size limit")
    return data


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON number: {value}")


def _is_finite_float32(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value) and abs(value) <= _FLOAT32_MAX
    except OverflowError:
        return False


def _parse_matrix(value: object, columns: int, name: str) -> np.ndarray:
    if not isinstance(value, list):
        raise TemplateError(f"{name} must be a JSON array")
    matrix: list[list[int | float]] = []
    for row in value:
        if not isinstance(row, list) or len(row) != columns:
            raise TemplateError(f"{name} has an invalid shape")
        if not all(_is_finite_float32(item) for item in row):
            raise TemplateError(f"{name} contains invalid values")
        matrix.append(row)
    try:
        parsed = np.asarray(matrix, dtype=np.float32).reshape(len(matrix), columns)
    except (OverflowError, ValueError) as exc:
        raise TemplateError(f"{name} contains invalid values") from exc
    if parsed.shape != (len(matrix), columns) or not np.all(np.isfinite(parsed)):
        raise TemplateError(f"{name} contains invalid values")
    return parsed


def deserialize_template(data: bytes) -> FingerprintTemplate:
    if not isinstance(data, (bytes, bytearray)):
        raise TemplateError("serialized template must be bytes")
    if not data or len(data) > MAX_SERIALIZED_BYTES:
        raise TemplateError("serialized template has an invalid size")
    try:
        payload = json.loads(
            bytes(data).decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise TemplateError("invalid serialized template JSON") from exc

    if not isinstance(payload, dict) or set(payload) != _JSON_FIELDS:
        raise TemplateError("serialized template has an invalid structure")
    version = payload["v"]
    if type(version) is not int or version != TEMPLATE_VERSION:
        raise TemplateError("unsupported fingerprint template version")
    if payload["modality"] != "fingerprint":
        raise TemplateError("invalid template modality")

    width = payload["w"]
    height = payload["h"]
    if (
        type(width) is not int
        or type(height) is not int
        or not MIN_SIDE <= width <= MAX_SIDE
        or not MIN_SIDE <= height <= MAX_SIDE
    ):
        raise TemplateError("invalid image dimensions")

    keypoints_raw = payload["keypoints_xy"]
    descriptors_raw = payload["descriptors"]
    if not isinstance(keypoints_raw, list) or not isinstance(descriptors_raw, list):
        raise TemplateError("template features must be JSON arrays")
    if len(keypoints_raw) > MAX_FEATURES:
        raise TemplateError("too many fingerprint features")
    if len(descriptors_raw) != len(keypoints_raw):
        raise TemplateError("feature counts do not match")

    keypoints_xy = _parse_matrix(keypoints_raw, 2, "keypoints_xy")
    descriptors = _parse_matrix(
        descriptors_raw,
        SIFT_DESCRIPTOR_SIZE,
        "descriptors",
    )
    if (
        np.any(keypoints_xy[:, 0] < 0)
        or np.any(keypoints_xy[:, 0] >= width)
        or np.any(keypoints_xy[:, 1] < 0)
        or np.any(keypoints_xy[:, 1] >= height)
    ):
        raise TemplateError("keypoints are outside the image bounds")

    return FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=keypoints_xy,
        descriptors=descriptors,
        width=width,
        height=height,
    )
