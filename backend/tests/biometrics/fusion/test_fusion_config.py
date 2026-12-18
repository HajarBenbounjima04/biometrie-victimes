import json

import pytest
from pydantic import ValidationError

from app.biometrics.fusion import FusionConfig, load_fusion_config


def _config_data():
    return {
        "weights": {"face": 0.5, "fingerprint": 0.5},
        "face_min": -1.0,
        "face_max": 1.0,
        "fp_min": 0.0,
        "fp_max": 1.0,
        "version": "test-v1",
        "provisional": True,
    }


def test_load_fusion_config_from_default_path():
    config = load_fusion_config()

    assert 0.0 <= config.weights.face <= 1.0
    assert 0.0 <= config.weights.fingerprint <= 1.0
    assert config.weights.face + config.weights.fingerprint == pytest.approx(1.0)
    assert config.face_min < config.face_max
    assert config.fp_min < config.fp_max
    assert config.provisional is False
    assert config.tuning is not None
    assert config.tuning.split == "dev"
    assert config.tuning.dev_only is True
    assert config.tuning.production_ready is False
    assert config.tuning.low_sample_size is True
    assert config.tuning.limitations


def test_load_fusion_config_from_explicit_path(tmp_path):
    config_path = tmp_path / "fusion.json"
    config_path.write_text(json.dumps(_config_data()), encoding="utf-8")

    config = load_fusion_config(config_path)

    assert config.version == "test-v1"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("weights", {"face": 0.2, "fingerprint": 0.2}, "weights must sum to 1"),
        ("face_max", -2.0, "face_max must be greater than face_min"),
        ("fp_max", -1.0, "fp_max must be greater than fp_min"),
    ],
)
def test_fusion_config_rejects_invalid_weights_or_bounds(field, value, message):
    data = _config_data()
    data[field] = value

    with pytest.raises(ValidationError, match=message):
        FusionConfig.model_validate(data)


def test_load_fusion_config_raises_for_missing_file(tmp_path):
    missing_path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError, match="Fusion configuration not found"):
        load_fusion_config(missing_path)


def test_load_fusion_config_rejects_invalid_json(tmp_path):
    config_path = tmp_path / "fusion.json"
    config_path.write_text("{", encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid fusion configuration JSON"):
        load_fusion_config(config_path)
