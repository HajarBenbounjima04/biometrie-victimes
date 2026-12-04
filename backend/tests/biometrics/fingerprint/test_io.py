"""Tests de décodage ajoutés en T09.2."""

import cv2
import numpy as np
import pytest

from app.biometrics.fingerprint.errors import (
    FP_DECODE_ERROR,
    FP_TOO_LARGE,
    FP_TOO_SMALL,
    AcquisitionError,
)
from app.biometrics.fingerprint.io import (
    MAX_IMAGE_BYTES,
    MAX_SIDE,
    MIN_SIDE,
    decode_image,
)


def _encoded_image(extension: str, width: int = 64, height: int = 64) -> bytes:
    source = np.full((height, width), 127, dtype=np.uint8)
    encoded, buffer = cv2.imencode(extension, source)
    assert encoded
    return buffer.tobytes()


@pytest.mark.parametrize(
    ("extension", "signature"),
    [
        (".bmp", b"BM"),
        (".jpg", b"\xff\xd8\xff"),
        (".png", b"\x89PNG\r\n\x1a\n"),
    ],
)
def test_supported_image_signatures_decode_to_grayscale_uint8(extension, signature):
    payload = _encoded_image(extension)

    assert payload.startswith(signature)
    image = decode_image(payload)
    assert image.shape == (64, 64)
    assert image.dtype == np.uint8


def test_synthetic_fingerprint_fixture_decodes(synthetic_fingerprint):
    image = decode_image(synthetic_fingerprint)
    assert image is not None
    assert image.shape == (256, 256)
    assert image.dtype == np.uint8
    assert image.min() < 10
    assert image.max() > 245


@pytest.mark.parametrize("payload", [b"", b"not an image", b"GIF89a..."])
def test_empty_or_unsupported_payloads_are_rejected(payload):
    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_DECODE_ERROR


def test_non_bytes_payload_is_rejected():
    with pytest.raises(AcquisitionError) as exc:
        decode_image("not bytes")  # type: ignore[arg-type]
    assert exc.value.code == FP_DECODE_ERROR


def test_truncated_png_is_rejected():
    with pytest.raises(AcquisitionError) as exc:
        decode_image(b"\x89PNG\r\n\x1a\n" + b"\x00" * 8)
    assert exc.value.code == FP_DECODE_ERROR


def test_payload_over_5_mib_is_rejected_before_decode():
    payload = b"\x89PNG\r\n\x1a\n" + b"\x00" * MAX_IMAGE_BYTES

    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_TOO_LARGE


def test_image_below_minimum_side_is_rejected():
    with pytest.raises(AcquisitionError) as exc:
        decode_image(_encoded_image(".png", width=1, height=1))
    assert exc.value.code == FP_TOO_SMALL


def test_image_above_maximum_side_is_rejected():
    payload = _encoded_image(".png", width=MAX_SIDE + 1, height=MIN_SIDE)

    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_TOO_LARGE
