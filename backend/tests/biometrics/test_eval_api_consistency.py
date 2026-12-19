"""Tests unitaires synthétiques de la validation API T21.5."""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

api_consistency = importlib.import_module("eval.api_consistency")


def test_summarize_latency_reports_quantiles_and_limit() -> None:
    summary = api_consistency.summarize_latency(
        [0.10, 0.20, 0.30, 0.40, 1.00],
        limit_seconds=1.5,
    )

    assert summary["runs"] == 5
    assert summary["min_seconds"] == 0.1
    assert summary["median_seconds"] == 0.3
    assert summary["p95_seconds"] == pytest.approx(0.88)
    assert summary["max_seconds"] == 1.0
    assert summary["limit_seconds"] == 1.5
    assert summary["passed"] is True

    strict = api_consistency.summarize_latency([0.5], limit_seconds=0.5)
    assert strict["passed"] is False


@pytest.mark.parametrize(
    ("durations", "limit"),
    [
        ([], 1.0),
        ([0.1], 0.0),
        ([0.1], float("inf")),
        ([-0.1], 1.0),
        ([float("nan")], 1.0),
    ],
)
def test_summarize_latency_rejects_invalid_inputs(
    durations: list[float], limit: float
) -> None:
    with pytest.raises(ValueError):
        api_consistency.summarize_latency(durations, limit_seconds=limit)


def _clean_verify_payload() -> dict[str, object]:
    return {
        "decision_id": "d-1",
        "pseudonym": "P-AAAAAAAAAAAAAAAA",
        "zone": "ACCEPT",
        "fused_score": 0.8,
        "mode": "BOTH",
        "thresholds_version": "dev-calibrated-2026-12-18",
        "face_score": 0.5,
        "finger_score": 0.05,
    }


def test_scan_response_accepts_clean_verify_and_identify_payloads() -> None:
    assert (
        api_consistency.scan_response_for_leaks(
            endpoint="/verify",
            status_code=200,
            payload=_clean_verify_payload(),
            headers={"content-type": "application/json"},
        )
        == []
    )
    identify_payload = {
        "query_id": "q-1",
        "zone": "REVIEW",
        "candidates": [
            {
                "decision_id": "d-1",
                "pseudonym": "P-AAAAAAAAAAAAAAAA",
                "fused_score": 0.7,
                "zone": "ACCEPT",
                "rank": 1,
                "ambiguous": True,
                "face_score": 0.4,
                "finger_score": None,
            }
        ],
    }
    assert (
        api_consistency.scan_response_for_leaks(
            endpoint="/identify",
            status_code=200,
            payload=identify_payload,
        )
        == []
    )


def test_scan_response_detects_forbidden_keys_and_shapes() -> None:
    payload = _clean_verify_payload()
    payload["embedding"] = [0.1, 0.2]
    assert "forbidden_key" in api_consistency.scan_response_for_leaks(
        endpoint="/verify", status_code=200, payload=payload
    )

    assert "unexpected_success_keys" in api_consistency.scan_response_for_leaks(
        endpoint="/verify",
        status_code=200,
        payload={**_clean_verify_payload(), "extra": 1},
    )

    bad_candidate = {
        "query_id": "q-1",
        "zone": "ACCEPT",
        "candidates": [{"pseudonym": "P-AAAAAAAAAAAAAAAA"}],
    }
    assert "unexpected_candidate_keys" in api_consistency.scan_response_for_leaks(
        endpoint="/identify", status_code=200, payload=bad_candidate
    )


def test_scan_response_detects_literals_long_tokens_and_technical_details() -> None:
    payload = _clean_verify_payload()
    payload["pseudonym"] = "SUBJ_054"
    assert "forbidden_body_literal" in api_consistency.scan_response_for_leaks(
        endpoint="/verify",
        status_code=200,
        payload=payload,
        forbidden_literals=("SUBJ_054",),
    )

    header_payload = _clean_verify_payload()
    assert "forbidden_header_literal" in api_consistency.scan_response_for_leaks(
        endpoint="/verify",
        status_code=200,
        payload=header_payload,
        headers={"x-debug": "SUBJ_054"},
        forbidden_literals=("SUBJ_054",),
    )

    long_payload = _clean_verify_payload()
    long_payload["pseudonym"] = "A" * 128
    assert "long_token" in api_consistency.scan_response_for_leaks(
        endpoint="/verify", status_code=200, payload=long_payload
    )

    technical_payload = _clean_verify_payload()
    technical_payload["pseudonym"] = "Traceback: secret"
    assert "technical_detail" in api_consistency.scan_response_for_leaks(
        endpoint="/verify", status_code=200, payload=technical_payload
    )


def test_scan_response_accepts_mapped_errors_and_flags_unexpected_errors() -> None:
    mapped = {
        "error": "acquisition_failed",
        "code": "PROBE_MISSING",
        "message": "Fournissez au moins une image (visage ou empreinte).",
    }
    assert (
        api_consistency.scan_response_for_leaks(
            endpoint="/verify", status_code=422, payload=mapped
        )
        == []
    )

    assert "unexpected_error_keys" in api_consistency.scan_response_for_leaks(
        endpoint="/verify",
        status_code=422,
        payload={**mapped, "embedding": "leak"},
    )

    assert "unexpected_error_keys" in api_consistency.scan_response_for_leaks(
        endpoint="/verify",
        status_code=400,
        payload={"unexpected": "value"},
    )


def test_compare_verify_payload_reports_value_presence_and_mode_differences() -> None:
    expected = {
        "face_score": 0.5,
        "finger_score": 0.05,
        "fused_score": 0.8,
        "mode": "BOTH",
        "zone": "ACCEPT",
    }
    mismatches, delta = api_consistency.compare_verify_payload(
        _clean_verify_payload(), expected
    )
    assert mismatches == []
    assert delta == 0.0

    within = _clean_verify_payload()
    within["face_score"] = 0.500005
    mismatches, delta = api_consistency.compare_verify_payload(within, expected)
    assert mismatches == []
    assert delta == pytest.approx(5e-6)

    outside = _clean_verify_payload()
    outside["face_score"] = 0.51
    mismatches, delta = api_consistency.compare_verify_payload(outside, expected)
    assert mismatches == ["score_value"]
    assert delta == pytest.approx(0.01)

    missing = _clean_verify_payload()
    missing["finger_score"] = None
    mismatches, _ = api_consistency.compare_verify_payload(missing, expected)
    assert mismatches == ["score_presence"]

    changed = _clean_verify_payload()
    changed["fused_score"] = 0.7
    changed["mode"] = "FACE_ONLY"
    changed["zone"] = "REVIEW"
    mismatches, _ = api_consistency.compare_verify_payload(changed, expected)
    assert set(mismatches) == {
        "fused_score_mismatch",
        "mode_mismatch",
        "zone_mismatch",
    }


def test_compare_identify_payload_checks_ranks_scores_and_global_zone() -> None:
    ranked = [
        {
            "pseudonym": "P-AAAAAAAAAAAAAAAA",
            "rank": 1,
            "fused_score": 0.7,
            "face_score": 0.4,
            "finger_score": 0.02,
            "zone": "ACCEPT",
            "ambiguous": True,
        },
        {
            "pseudonym": "P-BBBBBBBBBBBBBBBB",
            "rank": 2,
            "fused_score": 0.68,
            "face_score": 0.35,
            "finger_score": 0.01,
            "zone": "ACCEPT",
            "ambiguous": False,
        },
    ]
    payload = {
        "query_id": "q-1",
        "zone": "REVIEW",
        "candidates": [
            {
                "decision_id": "d-1",
                **ranked[0],
            },
            {
                "decision_id": "d-2",
                **ranked[1],
            },
        ],
    }
    mismatches, delta = api_consistency.compare_identify_payload(payload, ranked)
    assert mismatches == []
    assert delta == 0.0

    payload["candidates"][0]["fused_score"] = 0.6
    mismatches, _ = api_consistency.compare_identify_payload(payload, ranked)
    assert "score_value" in mismatches

    assert api_consistency.compare_identify_payload(
        {"query_id": "q-1", "zone": "REJECT", "candidates": []}, []
    ) == ([], 0.0)

    assert "candidate_count" in api_consistency.compare_identify_payload(
        {"query_id": "q-1", "zone": "REJECT", "candidates": []}, ranked
    )[0]


def test_make_synthetic_templates_is_deterministic_and_binary() -> None:
    first_face, first_fp = api_consistency.make_synthetic_templates()
    second_face, second_fp = api_consistency.make_synthetic_templates()

    assert first_face == second_face
    assert first_fp == second_fp
    assert len(first_face) == 1 + 512 * 4
    assert len(first_fp) > 1


def test_setup_isolated_environment_uses_temporary_sqlite(
    tmp_path: Path,
) -> None:
    keys = ("ENV", "CHALLENGE_STUB", "DATABASE_URL", "ALLOWED_ORIGINS")
    previous = {key: os.environ.get(key) for key in keys}
    try:
        api_consistency._setup_isolated_environment(tmp_path)
        assert os.environ["ENV"] == "test"
        assert os.environ["CHALLENGE_STUB"] == "true"
        assert os.environ["DATABASE_URL"] == (
            f"sqlite:///{tmp_path.as_posix()}/api_consistency.db"
        )
        assert os.environ["ALLOWED_ORIGINS"] == '["https://localhost:8443"]'
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_evaluate_api_consistency_refuses_imported_backend(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "environ", dict(os.environ))
    if "app.core.db" not in sys.modules:
        pytest.skip("Le backend n'est pas importé dans ce processus de test.")

    with pytest.raises(RuntimeError, match="processus dédié"):
        api_consistency.evaluate_api_consistency(
            scores_path=tmp_path / "scores_test.csv",
            dataset_csv=tmp_path / "subjects.csv",
            output_dir=tmp_path / "out",
            temp_dir=tmp_path / "runtime",
        )
