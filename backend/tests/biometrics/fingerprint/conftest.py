import os
from pathlib import Path

import cv2
import numpy as np
import pytest


@pytest.fixture
def DATA_DIR() -> Path:
    configured_path = os.environ.get("DATA_DIR")
    if configured_path:
        return Path(configured_path).expanduser()
    return Path(__file__).resolve().parents[3] / "data"


@pytest.fixture(autouse=True)
def skip_tests_without_dataset(request: pytest.FixtureRequest) -> None:
    if request.node.get_closest_marker("dataset") is None:
        return

    data_dir = request.getfixturevalue("DATA_DIR")
    if not data_dir.is_dir():
        pytest.skip("DATA_DIR is absent; dataset test skipped")


@pytest.fixture
def synthetic_fingerprint() -> bytes:
    coordinates = np.arange(256, dtype=np.float32)
    x, y = np.meshgrid(coordinates, coordinates)
    phase = x + 0.0007 * np.square(y - 128)
    ridges = 127.5 + 127.5 * np.sin(2 * np.pi * phase / 12)
    image = np.clip(ridges, 0, 255).astype(np.uint8)
    encoded, buffer = cv2.imencode(".png", image)
    if not encoded:
        raise RuntimeError("Could not encode the synthetic fingerprint image")
    return buffer.tobytes()
