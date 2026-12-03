# backend/tests/biometrics/test_face_image_io.py
import cv2
import numpy as np
import pytest

from app.biometrics.errors import FACE_DECODE_ERROR, FACE_TOO_LARGE, AcquisitionError
from app.biometrics.face.image_io import MAX_IMAGE_BYTES, decode_image


def _encoded(ext: str, size: int = 128) -> bytes:
    img = np.random.default_rng(1).integers(0, 256, size=(size, size, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(ext, img)
    assert ok
    return buf.tobytes()


@pytest.mark.parametrize("ext", [".jpg", ".png"])
def test_valid_image_decodes(ext):
    assert decode_image(_encoded(ext)).shape == (128, 128, 3)


@pytest.mark.parametrize(
    "payload",
    [b"", b"hello world", b"%PDF-1.4 fake", b"GIF89a...", b"\xff\xd8\xff" + b"garbage" * 10],
)
def test_non_image_payloads_are_rejected(payload):
    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FACE_DECODE_ERROR


def test_oversized_payload_is_rejected():
    with pytest.raises(AcquisitionError) as exc:
        decode_image(b"\xff\xd8\xff" + b"\x00" * MAX_IMAGE_BYTES)
    assert exc.value.code == FACE_TOO_LARGE


def test_tiny_image_is_rejected():
    with pytest.raises(AcquisitionError):
        decode_image(_encoded(".png", size=8))


def test_non_bytes_is_rejected():
    with pytest.raises(AcquisitionError):
        decode_image("not bytes")  # type: ignore[arg-type]
