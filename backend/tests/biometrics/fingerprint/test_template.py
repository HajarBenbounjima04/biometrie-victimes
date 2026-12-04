import json
from dataclasses import FrozenInstanceError

import numpy as np
import pytest

from app.biometrics.errors import TemplateError
from app.biometrics.fingerprint import FingerprintTemplate
from app.biometrics.fingerprint.template import (
    MAX_SERIALIZED_BYTES,
    TEMPLATE_VERSION,
    deserialize_template,
    serialize_template,
)


def make_template(count: int = 5) -> FingerprintTemplate:
    rng = np.random.default_rng(42)
    return FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=rng.uniform(0, 256, (count, 2)).astype(np.float32),
        descriptors=rng.random((count, 128), dtype=np.float32),
        width=256,
        height=256,
    )


def test_fingerprint_template_is_frozen_and_keeps_float32_features():
    keypoints_xy = np.array([[10, 20]], dtype=np.float32)
    descriptors = np.zeros((1, 128), dtype=np.float32)
    template = FingerprintTemplate(
        version=1,
        keypoints_xy=keypoints_xy,
        descriptors=descriptors,
        width=256,
        height=256,
    )

    assert np.array_equal(template.keypoints_xy, keypoints_xy)
    assert template.keypoints_xy.dtype == np.float32
    assert template.descriptors.dtype == np.float32
    assert (template.width, template.height) == (256, 256)
    with pytest.raises(FrozenInstanceError):
        setattr(template, "version", 2)
    with pytest.raises(ValueError):
        template.descriptors[0, 0] = 1


def test_fingerprint_template_rejects_mismatched_feature_counts():
    with pytest.raises(ValueError, match="one row per keypoint"):
        FingerprintTemplate(
            version=1,
            keypoints_xy=np.zeros((2, 2), dtype=np.float32),
            descriptors=np.zeros((1, 128), dtype=np.float32),
            width=256,
            height=256,
        )


def test_fingerprint_template_serialization_roundtrip():
    template = make_template()

    data = serialize_template(template)
    restored = deserialize_template(data)
    payload = json.loads(data)

    assert isinstance(data, bytes)
    assert payload["v"] == TEMPLATE_VERSION
    assert payload["modality"] == "fingerprint"
    assert set(payload) == {
        "v",
        "modality",
        "w",
        "h",
        "keypoints_xy",
        "descriptors",
    }
    assert restored.version == template.version
    assert (restored.width, restored.height) == (template.width, template.height)
    assert np.array_equal(restored.keypoints_xy, template.keypoints_xy)
    assert np.array_equal(restored.descriptors, template.descriptors)


def test_empty_fingerprint_template_serialization_roundtrip():
    template = make_template(count=0)

    restored = deserialize_template(serialize_template(template))

    assert restored.keypoints_xy.shape == (0, 2)
    assert restored.descriptors.shape == (0, 128)


@pytest.mark.parametrize("data", [b'{"v":', b"\xff"])
def test_deserialize_rejects_truncated_or_non_utf8_json(data):
    with pytest.raises(TemplateError):
        deserialize_template(data)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("v", 2),
        ("modality", "face"),
        ("w", True),
        ("h", 0),
    ],
)
def test_deserialize_rejects_unknown_version_or_invalid_metadata(field, value):
    payload = json.loads(serialize_template(make_template()))
    payload[field] = value

    with pytest.raises(TemplateError):
        deserialize_template(json.dumps(payload).encode("utf-8"))


def test_deserialize_rejects_keypoints_outside_image_bounds():
    payload = json.loads(serialize_template(make_template()))
    payload["keypoints_xy"][0][0] = payload["w"]

    with pytest.raises(TemplateError) as exc:
        deserialize_template(json.dumps(payload).encode("utf-8"))
    assert exc.value.message == "keypoints are outside the image bounds"


def test_deserialize_rejects_non_finite_descriptors():
    payload = json.loads(serialize_template(make_template()))
    payload["descriptors"][0][0] = float("nan")

    with pytest.raises(TemplateError):
        deserialize_template(json.dumps(payload).encode("utf-8"))


def test_deserialize_rejects_more_than_max_features():
    payload = json.loads(serialize_template(make_template(count=80)))
    payload["keypoints_xy"].append([1.0, 1.0])
    payload["descriptors"].append([0.0] * 128)

    with pytest.raises(TemplateError) as exc:
        deserialize_template(json.dumps(payload).encode("utf-8"))
    assert exc.value.message == "too many fingerprint features"


def test_deserialize_rejects_input_over_size_limit():
    with pytest.raises(TemplateError) as exc:
        deserialize_template(b" " * (MAX_SERIALIZED_BYTES + 1))
    assert exc.value.message == "serialized template has an invalid size"


def test_serialize_rejects_more_than_max_features():
    with pytest.raises(TemplateError) as exc:
        serialize_template(make_template(count=81))
    assert exc.value.message == "too many fingerprint features"


def test_deserialize_rejects_duplicate_json_fields():
    data = (
        b'{"v":1,"v":1,"modality":"fingerprint","w":256,"h":256,'
        b'"keypoints_xy":[],"descriptors":[]}'
    )

    with pytest.raises(TemplateError) as exc:
        deserialize_template(data)
    assert exc.value.message == "invalid serialized template JSON"
