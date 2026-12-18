import importlib
import json

import pytest

from app.biometrics.fusion import FusionConfig
from app.biometrics.fusion.normalize import MinMaxNormalizer
from app.decision import (
    CandidateScores,
    DecisionResult,
    RankedCandidate,
    Zone,
    decide_identification,
    decide_verification,
    initialize_decision_service,
)

service_module = importlib.import_module("app.decision.service")
thresholds_module = importlib.import_module("app.decision.thresholds")
fusion_module = importlib.import_module("app.biometrics.fusion.fuse")


@pytest.fixture(autouse=True)
def _synthetic_fusion_config(monkeypatch, tmp_path):
    """Isole les scores synthétiques des bornes calibrées sur le jeu dev."""
    config = FusionConfig.model_validate(
        {
            "weights": {"face": 0.5, "fingerprint": 0.5},
            "face_min": -1.0,
            "face_max": 1.0,
            "fp_min": 0.0,
            "fp_max": 1.0,
            "version": "test-v1",
            "provisional": True,
        }
    )
    monkeypatch.setattr(fusion_module, "_CONFIG", config)
    monkeypatch.setattr(
        fusion_module,
        "_FACE_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": -1.0, "max": 1.0}),
    )
    monkeypatch.setattr(
        fusion_module,
        "_FINGERPRINT_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": 0.0, "max": 1.0}),
    )

    thresholds_path = tmp_path / "thresholds.json"
    thresholds_path.write_text(
        json.dumps(
            {
                "t_low": 0.4,
                "t_high": 0.75,
                "delta": 0.05,
                "single_modality_bump": 0.1,
                "version": "provisional-v1",
                "provisional": True,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        thresholds_module,
        "DEFAULT_THRESHOLDS_PATH",
        thresholds_path,
    )
    monkeypatch.setattr(service_module, "_THRESHOLDS", None)


@pytest.mark.parametrize(
    ("face", "fingerprint", "expected_zone"),
    [
        (0.8, 0.6, Zone.ACCEPT),
        (0.0, 0.5, Zone.REVIEW),
        (-1.0, 0.0, Zone.REJECT),
    ],
)
def test_decide_verification_returns_expected_zone(face, fingerprint, expected_zone):
    result = decide_verification(face, fingerprint)

    assert isinstance(result, DecisionResult)
    assert result.zone is expected_zone
    assert result.thresholds_version == "provisional-v1"
    assert set(result.model_dump()) == {
        "zone",
        "fused_score",
        "mode",
        "thresholds_version",
    }


@pytest.mark.parametrize(
    ("face", "fingerprint", "expected_mode", "expected_zone"),
    [
        (0.8, None, "FACE_ONLY", Zone.ACCEPT),
        (None, 0.8, "FINGERPRINT_ONLY", Zone.REVIEW),
    ],
)
def test_decide_verification_supports_single_modality(
    face,
    fingerprint,
    expected_mode,
    expected_zone,
):
    result = decide_verification(face, fingerprint)

    assert result.mode == expected_mode
    assert result.zone is expected_zone


def test_decide_verification_rejects_both_modalities_missing():
    with pytest.raises(ValueError, match="at least one modality"):
        decide_verification(None, None)


def test_decide_identification_returns_ranked_candidates_and_marks_ambiguity():
    candidates = [
        CandidateScores(pseudonym="subject-a", fingerprint=0.8),
        CandidateScores(pseudonym="subject-b", fingerprint=0.77),
    ]

    result = decide_identification(candidates, top_k=2)

    assert all(isinstance(candidate, RankedCandidate) for candidate in result)
    assert [candidate.pseudonym for candidate in result] == [
        "subject-a",
        "subject-b",
    ]
    assert [candidate.ambiguous for candidate in result] == [True, False]
    assert all(candidate.zone is Zone.REVIEW for candidate in result)
    assert set(result[0].model_dump()) == {
        "pseudonym",
        "fused_score",
        "zone",
        "rank",
        "ambiguous",
    }


def test_decide_identification_applies_default_top_k():
    candidates = [
        CandidateScores(pseudonym=f"subject-{index}", fingerprint=0.9 - index * 0.1)
        for index in range(7)
    ]

    result = decide_identification(candidates)

    assert len(result) == 5


def test_initialize_decision_service_injects_threshold_load_audit_hook(monkeypatch):
    monkeypatch.setattr(service_module, "_THRESHOLDS", None)
    events = []

    thresholds = initialize_decision_service(
        audit_hook=lambda event, details: events.append((event, details))
    )

    assert thresholds.version == "provisional-v1"
    assert events == [("THRESHOLDS_LOADED", {"version": "provisional-v1"})]
