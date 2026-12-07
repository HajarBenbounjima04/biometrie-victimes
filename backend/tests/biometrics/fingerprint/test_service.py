import inspect
import logging

import numpy as np
import pytest

from app.biometrics.fingerprint import (
    FP_DECODE_ERROR,
    AcquisitionError,
    FingerprintTemplate,
    compare,
    compare_many,
    deserialize_template,
    extract_template,
    serialize_template,
)
from app.biometrics.fingerprint.template import TEMPLATE_VERSION


def make_template(seed: int) -> FingerprintTemplate:
    rng = np.random.default_rng(seed)
    return FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=rng.uniform(40, 216, (80, 2)).astype(np.float32),
        descriptors=rng.random((80, 128), dtype=np.float32),
        width=256,
        height=256,
    )


def test_extract_template_runs_full_pipeline_on_synthetic_fingerprint(synthetic_fingerprint):
    template = extract_template(synthetic_fingerprint)

    assert template.version == TEMPLATE_VERSION
    assert (template.width, template.height) == (256, 256)
    assert 12 <= len(template.keypoints_xy) <= 80
    assert template.keypoints_xy.shape == (len(template.descriptors), 2)
    assert template.descriptors.shape == (len(template.keypoints_xy), 128)
    self_score = compare(template, template)
    assert 0.0 <= self_score <= 1.0


def test_extract_template_does_not_write_files_or_log_sensitive_data(
    synthetic_fingerprint,
    tmp_path,
    monkeypatch,
    caplog,
):
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    entries_before = set(tmp_path.iterdir())

    template = extract_template(synthetic_fingerprint)

    assert set(tmp_path.iterdir()) == entries_before
    assert caplog.text == ""
    assert repr(template.keypoints_xy.tolist()) not in caplog.text


def test_extract_template_propagates_safe_acquisition_error():
    with pytest.raises(AcquisitionError) as exc:
        extract_template(b"")

    assert exc.value.code == FP_DECODE_ERROR
    assert "b''" not in exc.value.message


def test_compare_many_preserves_reference_order_and_supports_empty_list():
    probe = make_template(42)
    impostor = make_template(43)
    references = [impostor, probe]

    scores = compare_many(probe, references)

    assert scores == [compare(probe, impostor), compare(probe, probe)]
    assert scores[0] < scores[1]
    assert compare_many(probe, []) == []


def test_service_serialization_wrappers_roundtrip():
    template = make_template(42)

    restored = deserialize_template(serialize_template(template))

    assert restored.version == template.version
    assert np.array_equal(restored.keypoints_xy, template.keypoints_xy)
    assert np.array_equal(restored.descriptors, template.descriptors)


def test_public_service_signatures_match_the_contract():
    assert tuple(inspect.signature(extract_template).parameters) == ("image",)
    assert tuple(inspect.signature(compare).parameters) == ("a", "b")
    assert tuple(inspect.signature(compare_many).parameters) == ("probe", "refs")
    assert tuple(inspect.signature(serialize_template).parameters) == ("t",)
    assert tuple(inspect.signature(deserialize_template).parameters) == ("data",)
