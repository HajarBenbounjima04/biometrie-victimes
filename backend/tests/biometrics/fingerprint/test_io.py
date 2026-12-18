"""Tests de décodage ajoutés en T09.2."""

import struct
from io import BytesIO

import cv2
import numpy as np
import pytest
from PIL import Image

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


def _classic_tiff(endian: str, width: int, height: int, fill: int = 127) -> bytes:
    prefix = b"II" if endian == "<" else b"MM"
    pixels = bytes([fill]) * (width * height)
    entries = [
        (256, 4, 1, width),  # ImageWidth
        (257, 4, 1, height),  # ImageLength
        (258, 3, 1, 8),  # BitsPerSample
        (259, 3, 1, 1),  # Compression: none
        (262, 3, 1, 1),  # PhotometricInterpretation: BlackIsZero
        (273, 4, 1, 0),  # StripOffsets, fixed below
        (277, 3, 1, 1),  # SamplesPerPixel
        (278, 4, 1, height),  # RowsPerStrip
        (279, 4, 1, len(pixels)),  # StripByteCounts
    ]
    data_offset = 8 + 2 + len(entries) * 12 + 4
    entries[5] = (273, 4, 1, data_offset)

    output = bytearray(prefix + struct.pack(f"{endian}HI", 42, 8))
    output += struct.pack(f"{endian}H", len(entries))
    for tag, field_type, count, value in entries:
        output += struct.pack(f"{endian}HHI", tag, field_type, count)
        if field_type == 3:
            output += struct.pack(f"{endian}H", value) + b"\x00\x00"
        else:
            output += struct.pack(f"{endian}I", value)
    output += struct.pack(f"{endian}I", 0)
    assert len(output) == data_offset
    output += pixels
    return bytes(output)


def _pillow_tiff(
    width: int,
    height: int,
    *,
    pages: int = 1,
    compression: str | None = None,
    fill: int = 127,
) -> bytes:
    images = [Image.new("L", (width, height), fill + index) for index in range(pages)]
    buffer = BytesIO()
    save_options = {}
    if pages > 1:
        save_options["save_all"] = True
        save_options["append_images"] = images[1:]
    if compression is not None:
        save_options["compression"] = compression
    try:
        images[0].save(buffer, format="TIFF", **save_options)
    finally:
        for image in images:
            image.close()
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("endian", "signature"),
    [("<", b"II*\x00"), (">", b"MM\x00*")],
    ids=["little_endian", "big_endian"],
)
def test_valid_classic_tiff_decodes_to_grayscale_uint8(endian, signature):
    payload = _classic_tiff(endian, 64, 64, fill=173)

    assert payload.startswith(signature)
    image = decode_image(payload)
    assert image.shape == (64, 64)
    assert image.ndim == 2
    assert image.dtype == np.uint8
    assert np.all(image == 173)


def test_compressed_tiff_within_limits_decodes_to_grayscale_uint8():
    payload = _pillow_tiff(128, 96, compression="tiff_deflate", fill=42)

    image = decode_image(payload)
    assert image.shape == (96, 128)
    assert image.dtype == np.uint8
    assert np.all(image == 42)


@pytest.mark.parametrize("cut_bytes", [8, 32, 64])
def test_truncated_tiff_is_rejected(cut_bytes):
    payload = _classic_tiff("<", 64, 64)

    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload[:-cut_bytes])
    assert exc.value.code == FP_DECODE_ERROR


@pytest.mark.parametrize(
    "payload",
    [
        b"II+\x00" + b"\x00" * 64,
        b"MM\x00+" + b"\x00" * 64,
        b"II*\x01" + b"\x00" * 64,
    ],
)
def test_bigtiff_and_invalid_tiff_signatures_are_rejected(payload):
    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_DECODE_ERROR


def test_tiff_payload_over_5_mib_is_rejected():
    payload = b"II*\x00" + b"\x00" * MAX_IMAGE_BYTES

    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_TOO_LARGE


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (MIN_SIDE - 1, MIN_SIDE),
        (MIN_SIDE, MIN_SIDE - 1),
    ],
)
def test_tiff_below_minimum_side_is_rejected(width, height):
    payload = _classic_tiff("<", width, height)

    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_TOO_SMALL


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (MAX_SIDE + 1, MIN_SIDE),
        (MIN_SIDE, MAX_SIDE + 1),
    ],
)
def test_tiff_above_maximum_side_is_rejected(width, height):
    payload = _classic_tiff("<", width, height)

    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_TOO_LARGE


def test_multipage_tiff_is_rejected_before_pixel_decode(monkeypatch):
    payload = _pillow_tiff(64, 64, pages=2)

    def forbidden_load(self):
        raise AssertionError("TIFF pixels must not be decoded")

    monkeypatch.setattr(Image.Image, "load", forbidden_load)
    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_DECODE_ERROR


def test_compressed_tiff_over_maximum_side_is_rejected_before_pixel_decode(
    monkeypatch,
):
    payload = _pillow_tiff(
        MAX_SIDE + 1,
        MIN_SIDE,
        compression="tiff_deflate",
        fill=0,
    )
    assert len(payload) < (MAX_SIDE + 1) * MIN_SIDE // 10

    def forbidden_load(self):
        raise AssertionError("TIFF pixels must not be decoded")

    monkeypatch.setattr(Image.Image, "load", forbidden_load)
    with pytest.raises(AcquisitionError) as exc:
        decode_image(payload)
    assert exc.value.code == FP_TOO_LARGE


def test_unexpected_tiff_decoder_error_is_not_swallowed(monkeypatch):
    payload = _classic_tiff("<", 64, 64)

    def broken_open(*args, **kwargs):
        raise RuntimeError("unexpected decoder failure")

    monkeypatch.setattr("PIL.Image.open", broken_open)
    with pytest.raises(RuntimeError, match="unexpected decoder failure"):
        decode_image(payload)
