import importlib
import json
import math

import pytest
from pydantic import ValidationError

from app.biometrics.fusion import FusionMode
from app.decision import Thresholds, Zone, decide, load_thresholds

engine_module = importlib.import_module("app.decision.engine")
thresholds_module = importlib.import_module("app.decision.thresholds")


def _thresholds_data(**overrides):
    data = {
        "t_low": 0.4,
        "t_high": 0.75,
        "delta": 0.05,
        "single_modality_bump": 0.1,
        "version": "test-v1",
        "provisional": True,
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0.3999, Zone.REJECT),
        (0.4, Zone.REVIEW),
        (0.7499, Zone.REVIEW),
        (0.75, Zone.ACCEPT),
    ],
)
def test_decide_uses_inclusive_low_and_high_boundaries(monkeypatch, score, expected):
    monkeypatch.setattr(
        engine_module,
        "_THRESHOLDS",
        Thresholds.model_validate(_thresholds_data()),
    )

    assert decide(score, FusionMode.BOTH) is expected


@pytest.mark.parametrize("mode", [FusionMode.FACE_ONLY, FusionMode.FINGERPRINT_ONLY])
def test_decide_raises_high_threshold_in_single_modality_mode(monkeypatch, mode):
    monkeypatch.setattr(
        engine_module,
        "_THRESHOLDS",
        Thresholds.model_validate(_thresholds_data()),
    )

    assert decide(0.75, mode) is Zone.REVIEW
    assert decide(0.85, mode) is Zone.ACCEPT


def test_decide_caps_single_modality_threshold_at_one(monkeypatch):
    thresholds = Thresholds.model_validate(
        _thresholds_data(t_high=0.95, single_modality_bump=0.2)
    )
    monkeypatch.setattr(engine_module, "_THRESHOLDS", thresholds)

    assert decide(0.99, FusionMode.FACE_ONLY) is Zone.REVIEW
    assert decide(1.0, FusionMode.FACE_ONLY) is Zone.ACCEPT


@pytest.mark.parametrize(
    "overrides",
    [
        {"t_low": -0.1},
        {"t_high": 1.1},
        {"t_low": 0.75, "t_high": 0.75},
        {"delta": -0.01},
        {"single_modality_bump": -0.01},
        {"t_low": math.nan},
    ],
)
def test_thresholds_reject_invalid_values(overrides):
    with pytest.raises(ValidationError):
        Thresholds.model_validate(_thresholds_data(**overrides))


def test_load_thresholds_reads_calibrated_default_configuration():
    expected = json.loads(
        thresholds_module.DEFAULT_THRESHOLDS_PATH.read_text(encoding="utf-8")
    )
    thresholds = load_thresholds()

    assert thresholds.model_dump(mode="json") == expected
    assert thresholds.version.startswith("dev-calibrated-")
    assert thresholds.provisional is False


def test_load_thresholds_accepts_an_explicit_path(tmp_path):
    path = tmp_path / "thresholds.json"
    path.write_text(json.dumps(_thresholds_data()), encoding="utf-8")

    assert load_thresholds(path).t_high == 0.75


def test_load_thresholds_calls_audit_hook_with_loaded_version(tmp_path):
    path = tmp_path / "thresholds.json"
    path.write_text(json.dumps(_thresholds_data(version="audit-v2")), encoding="utf-8")
    events = []

    thresholds = load_thresholds(
        path,
        audit_hook=lambda event, details: events.append((event, details)),
    )

    assert thresholds.version == "audit-v2"
    assert events == [("THRESHOLDS_LOADED", {"version": "audit-v2"})]


def test_load_thresholds_without_audit_hook_succeeds():
    thresholds = load_thresholds()
    explicit = load_thresholds(thresholds_module.DEFAULT_THRESHOLDS_PATH)

    assert thresholds == explicit
    assert thresholds.version.startswith("dev-calibrated-")
    assert thresholds.provisional is False


@pytest.mark.parametrize(
    ("score", "mode"),
    [
        (math.nan, FusionMode.BOTH),
        (math.inf, FusionMode.BOTH),
        (-0.01, FusionMode.BOTH),
        (1.01, FusionMode.BOTH),
        (0.5, "BOTH"),
    ],
)
def test_decide_rejects_invalid_score_or_mode(score, mode):
    with pytest.raises(ValueError):
        decide(score, mode)
