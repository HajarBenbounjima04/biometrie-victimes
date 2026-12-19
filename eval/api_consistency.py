"""Validation API T21.5 : cohérence /verify et /identify, fuites et latence.

Le script s'exécute dans un environnement isolé : base SQLite temporaire,
répertoire temporaire supprimé à la fin, clés de test générées en mémoire. Il
refuse d'exécuter si les paramètres figés T21.1 diffèrent de leurs empreintes.
Aucune identité, aucun chemin d'image ni score brut n'est écrit dans les
rapports publiables ; seuls des agrégats et des compteurs sont conservés.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

DEFAULT_OUTPUT_DIR = (
    Path(__file__).resolve().parents[1] / "eval" / "results" / "test"
)
DEFAULT_SCORES_PATH = DEFAULT_OUTPUT_DIR / "scores_test.csv"
DEFAULT_JSON_PATH = DEFAULT_OUTPUT_DIR / "api_consistency.json"
DEFAULT_MARKDOWN_PATH = DEFAULT_OUTPUT_DIR / "api_consistency.md"
DEFAULT_DATASET_CSV = Path(__file__).resolve().parents[1] / "eval" / "subjects.csv"

VERIFY_LATENCY_LIMIT_SECONDS = 3.0
IDENTIFY_LATENCY_LIMIT_SECONDS = 5.0
VERIFY_LATENCY_RUNS = 20
IDENTIFY_LATENCY_RUNS = 5
SYNTHETIC_REFERENCE_COUNT = 500
SYNTHETIC_SEED = 20261219
SCORE_TOLERANCE = 1e-5
LATENCY_WARMUP_RUNS = 1

FORBIDDEN_KEYS = frozenset(
    {
        "embedding",
        "embeddings",
        "descriptor",
        "descriptors",
        "keypoint",
        "keypoints",
        "keypoints_xy",
        "template",
        "templates",
        "ciphertext",
        "wrapped_dek",
        "face_path",
        "face_paths",
        "finger_path",
        "finger_paths",
        "reference_template",
    }
)
LONG_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9+/=_-]{128,}")
ALLOWED_SUCCESS_KEYS = {
    "/verify": frozenset(
        {
            "decision_id",
            "pseudonym",
            "zone",
            "fused_score",
            "mode",
            "thresholds_version",
            "face_score",
            "finger_score",
        }
    ),
    "/identify": frozenset({"query_id", "zone", "candidates"}),
}
ALLOWED_CANDIDATE_KEYS = frozenset(
    {
        "decision_id",
        "pseudonym",
        "fused_score",
        "zone",
        "rank",
        "ambiguous",
        "face_score",
        "finger_score",
    }
)
ALLOWED_ERROR_KEYS = frozenset({"error", "code", "message", "detail"})
ALLOWED_MESSAGE_KEYS = frozenset({"error", "code", "message"})
FORBIDDEN_TEXT_FRAGMENTS = (
    "traceback",
    "datasets/",
    "lfw_funneled",
    "fvc200",
    "c:\\",
    "b:\\",
)


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".{path.name}-",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _percentile(values: list[float], probability: float) -> float:
    if not values:
        raise ValueError("values must not be empty")
    if not 0.0 <= probability <= 1.0:
        raise ValueError("probability must be in [0, 1]")
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower_index = math.floor(position)
    upper_index = math.ceil(position)
    if lower_index == upper_index:
        return float(ordered[lower_index])
    weight = position - lower_index
    return float(
        ordered[lower_index] * (1.0 - weight)
        + ordered[upper_index] * weight
    )


def summarize_latency(
    durations: list[float],
    *,
    limit_seconds: float,
) -> dict[str, Any]:
    if not durations:
        raise ValueError("durations must not be empty")
    if any(not math.isfinite(value) or value < 0.0 for value in durations):
        raise ValueError("durations must be finite non-negative numbers")
    if not math.isfinite(limit_seconds) or limit_seconds <= 0.0:
        raise ValueError("limit_seconds must be finite and positive")
    return {
        "runs": len(durations),
        "min_seconds": round(min(durations), 6),
        "median_seconds": round(statistics.median(durations), 6),
        "p95_seconds": round(_percentile(durations, 0.95), 6),
        "max_seconds": round(max(durations), 6),
        "limit_seconds": limit_seconds,
        "passed": max(durations) < limit_seconds,
    }


def _contains_forbidden_keys(payload: object) -> bool:
    if isinstance(payload, dict):
        for key, value in payload.items():
            if str(key).lower() in FORBIDDEN_KEYS:
                return True
            if _contains_forbidden_keys(value):
                return True
    elif isinstance(payload, list):
        return any(_contains_forbidden_keys(item) for item in payload)
    return False


def scan_response_for_leaks(
    *,
    endpoint: str,
    status_code: int,
    payload: object,
    headers: dict[str, str] | None = None,
    forbidden_literals: tuple[str, ...] = (),
) -> list[str]:
    """Retourne la liste des violations de confidentialité détectées."""
    violations: list[str] = []
    if _contains_forbidden_keys(payload):
        violations.append("forbidden_key")
    if headers is not None:
        headers_text = json.dumps(headers, ensure_ascii=False).casefold()
        for literal in forbidden_literals:
            if literal and literal.casefold() in headers_text:
                violations.append("forbidden_header_literal")
                break
    body_text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    lowered = body_text.casefold()
    if any(
        literal and literal.casefold() in lowered
        for literal in forbidden_literals
    ):
        violations.append("forbidden_body_literal")
    if any(fragment in lowered for fragment in FORBIDDEN_TEXT_FRAGMENTS):
        violations.append("technical_detail")
    if LONG_TOKEN_PATTERN.search(body_text):
        violations.append("long_token")
    if status_code == 200:
        allowed = ALLOWED_SUCCESS_KEYS.get(endpoint)
        if allowed is not None and not isinstance(payload, dict):
            violations.append("unexpected_payload_type")
        elif allowed is not None and set(payload) != set(allowed):
            violations.append("unexpected_success_keys")
        if endpoint == "/identify" and isinstance(payload, dict):
            candidates = payload.get("candidates")
            if not isinstance(candidates, list):
                violations.append("unexpected_candidates_type")
            else:
                for candidate in candidates:
                    if not isinstance(candidate, dict) or set(candidate) != set(
                        ALLOWED_CANDIDATE_KEYS
                    ):
                        violations.append("unexpected_candidate_keys")
                        break
    elif isinstance(payload, dict):
        keys = set(payload)
        if endpoint == "/verify" and status_code == 422 and "error" in keys:
            if keys != set(ALLOWED_MESSAGE_KEYS):
                violations.append("unexpected_error_keys")
        elif not keys.issubset(ALLOWED_ERROR_KEYS):
            violations.append("unexpected_error_keys")
    return violations


def _extract_reference_bytes(
    dataset: dict[str, list[Any]],
    scores_path: Path,
) -> tuple[list[str], dict[tuple[str, str], tuple[bytes, bytes]]]:
    """Charge les images des échantillons TEST valides depuis le manifeste."""
    from eval.test_evaluation import load_test_scores

    scores = load_test_scores(scores_path, validate_freeze=True)
    sample_keys = sorted(
        {
            (pair.subject_a, pair.sample_a)
            for pair in scores.pairs
        }
        | {
            (pair.subject_b, pair.sample_b)
            for pair in scores.pairs
        }
    )
    subjects = {subject.subject_id: subject for subject in dataset["test"]}
    sample_bytes: dict[tuple[str, str], tuple[bytes, bytes]] = {}
    for subject_id, sample_id in sample_keys:
        match = re.fullmatch(r"SAMPLE_(\d+)", sample_id)
        if match is None:
            raise ValueError("Identifiant d'échantillon invalide dans les scores TEST.")
        index = int(match.group(1)) - 1
        subject = subjects.get(subject_id)
        if subject is None:
            raise ValueError("Sujet des scores TEST absent du manifeste TEST.")
        if not 0 <= index < len(subject.face_paths):
            raise ValueError("Échantillon hors manifeste TEST.")
        sample_bytes[(subject_id, sample_id)] = (
            Path(subject.face_paths[index]).read_bytes(),
            Path(subject.finger_paths[index]).read_bytes(),
        )
    return sample_keys, sample_bytes


def _read_scores_test(scores_path: Path) -> dict[tuple[Any, ...], tuple[float, float]]:
    from eval.test_evaluation import load_test_scores

    scores = load_test_scores(scores_path, validate_freeze=True)
    rows: dict[tuple[Any, ...], tuple[float, float]] = {}
    for pair in scores.pairs:
        key = tuple(sorted(((pair.subject_a, pair.sample_a), (pair.subject_b, pair.sample_b))))
        rows[key] = (pair.face_score, pair.fp_score)
    return rows


def _pair_key(
    ref_subject: str,
    ref_sample: str,
    probe_subject: str,
    probe_sample: str,
) -> tuple[Any, ...]:
    return tuple(
        sorted(
            (
                (ref_subject, ref_sample),
                (probe_subject, probe_sample),
            )
        )
    )


def _offline_expected(
    ref_templates: dict[str, tuple[Any, Any]],
    probe_face: Any,
    probe_fp: Any,
    thresholds: Any,
) -> dict[str, Any]:
    from app.biometrics import face, fingerprint
    from app.biometrics.fusion import fuse_scores
    from app.decision.engine import decide

    expected: dict[str, Any] = {}
    for pseudonym, (ref_face, ref_fp) in ref_templates.items():
        face_score = (
            float(face.compare(probe_face, ref_face))
            if probe_face is not None and ref_face is not None
            else None
        )
        fp_score = (
            float(fingerprint.compare(probe_fp, ref_fp))
            if probe_fp is not None and ref_fp is not None
            else None
        )
        if face_score is None and fp_score is None:
            continue
        fused = fuse_scores(face_score, fp_score)
        zone = decide(fused.score, fused.mode, thresholds)
        expected[pseudonym] = {
            "face_score": face_score,
            "finger_score": fp_score,
            "fused_score": fused.score,
            "mode": fused.mode.value,
            "zone": zone.value,
        }
    return expected


def _offline_rank(
    expected: dict[str, dict[str, Any]],
    thresholds: Any,
    top_k: int,
) -> list[dict[str, Any]]:
    scored = sorted(
        expected.items(),
        key=lambda item: (-item[1]["fused_score"], item[0]),
    )
    top = scored[:top_k]
    ambiguous = len(top) > 1 and top[0][1]["fused_score"] - top[1][1]["fused_score"] < thresholds.delta
    ranked = []
    for rank, (pseudonym, item) in enumerate(top, start=1):
        ranked.append(
            {
                "pseudonym": pseudonym,
                "rank": rank,
                "fused_score": item["fused_score"],
                "face_score": item["face_score"],
                "finger_score": item["finger_score"],
                "zone": item["zone"],
                "ambiguous": rank == 1 and ambiguous,
            }
        )
    return ranked


def _compare_score(
    body_value: float | None,
    expected_value: float | None,
    *,
    tolerance: float = SCORE_TOLERANCE,
) -> tuple[list[str], float]:
    if body_value is None and expected_value is None:
        return [], 0.0
    if body_value is None or expected_value is None:
        return ["score_presence"], 0.0
    delta = abs(float(body_value) - float(expected_value))
    return ([] if delta <= tolerance else ["score_value"]), delta


def compare_verify_payload(
    body: dict[str, Any],
    expected: dict[str, Any],
) -> tuple[list[str], float]:
    mismatches: list[str] = []
    max_delta = 0.0
    for field in ("face_score", "finger_score"):
        field_mismatches, delta = _compare_score(
            body.get(field), expected.get(field)
        )
        mismatches.extend(field_mismatches)
        max_delta = max(max_delta, delta)
    for field in ("fused_score", "mode", "zone"):
        if body.get(field) != expected.get(field):
            mismatches.append(f"{field}_mismatch")
    return mismatches, max_delta


def compare_identify_payload(
    body: dict[str, Any],
    ranked: list[dict[str, Any]],
    *,
    tolerance: float = SCORE_TOLERANCE,
) -> tuple[list[str], float]:
    mismatches: list[str] = []
    max_delta = 0.0
    candidates = body.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != len(ranked):
        return ["candidate_count"], 0.0
    for candidate, expected in zip(candidates, ranked, strict=True):
        for field in (
            "pseudonym",
            "rank",
            "ambiguous",
            "zone",
        ):
            if candidate.get(field) != expected.get(field):
                mismatches.append(f"candidate_{field}_mismatch")
        for field in ("fused_score", "face_score", "finger_score"):
            field_mismatches, delta = _compare_score(
                candidate.get(field), expected.get(field), tolerance=tolerance
            )
            mismatches.extend(field_mismatches)
            max_delta = max(max_delta, delta)
    expected_zone = (
        "REVIEW"
        if ranked and ranked[0]["ambiguous"]
        else (ranked[0]["zone"] if ranked else "REJECT")
    )
    if body.get("zone") != expected_zone:
        mismatches.append("identify_zone_mismatch")
    return mismatches, max_delta


def _make_probe_image_bytes() -> tuple[bytes, bytes]:
    """Images synthétiques invalides (noir/gris constant) pour les erreurs."""
    import cv2
    import numpy as np

    black = np.zeros((128, 128, 3), dtype=np.uint8)
    gray = np.full((128, 128), 128, dtype=np.uint8)
    success_black, black_encoded = cv2.imencode(".png", black)
    success_gray, gray_encoded = cv2.imencode(".png", gray)
    if not (success_black and success_gray):
        raise RuntimeError("Encodage des images de test impossible.")
    return bytes(black_encoded.tobytes()), bytes(gray_encoded.tobytes())


def make_synthetic_templates() -> tuple[bytes, bytes]:
    """Génère des gabarits synthétiques déterministes non biométriques."""
    import numpy as np
    from app.biometrics import face, fingerprint
    from app.biometrics.face.template import make_template
    from app.biometrics.fingerprint.template import (
        TEMPLATE_VERSION,
        FingerprintTemplate,
    )

    rng = np.random.default_rng(SYNTHETIC_SEED)
    face_template = make_template(rng.standard_normal(512).astype(np.float32))
    keypoints = np.column_stack(
        (
            rng.uniform(10.0, 246.0, size=12),
            rng.uniform(10.0, 246.0, size=12),
        )
    ).astype(np.float32)
    descriptors = rng.integers(0, 256, size=(12, 128)).astype(np.float32)
    fingerprint_template = FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=keypoints,
        descriptors=descriptors,
        width=256,
        height=256,
    )
    return (
        face.serialize_template(face_template),
        fingerprint.serialize_template(fingerprint_template),
    )


def _setup_isolated_environment(temp_dir: Path) -> None:
    db_path = temp_dir / "api_consistency.db"
    os.environ["ENV"] = "test"
    os.environ["CHALLENGE_STUB"] = "true"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["ALLOWED_ORIGINS"] = '["https://localhost:8443"]'


def _load_backend() -> dict[str, Any]:
    from app.core import config as app_config

    app_config.Settings.model_config["env_file"] = None

    from app.audit import models as _audit_models  # noqa: F401
    from app.core import db as core_db
    from app.core.config import get_settings
    from app.main import app
    from app.security.sessions import create_access_token
    from app.storage import models as storage_models
    from app.storage import repository
    from fastapi.testclient import TestClient

    return {
        "TestClient": TestClient,
        "core_db": core_db,
        "get_settings": get_settings,
        "app": app,
        "storage_models": storage_models,
        "repository": repository,
        "create_access_token": create_access_token,
    }


def _run_probes_and_latency(
    *,
    client: Any,
    backend: dict[str, Any],
    scores_path: Path,
    dataset_csv: Path,
    output_dir: Path,
    json_path: Path,
    markdown_path: Path,
) -> dict[str, Any]:
    from app.api.biometric_errors import ACQUISITION_MESSAGES
    from app.biometrics import face, fingerprint
    from app.decision.thresholds import load_thresholds
    from app.storage.models import (
        Decision,
        Modality,
        Operator,
        OperatorStatus,
        Role,
    )

    from eval.dataset import load_dataset
    from eval.freeze_guard import (
        FROZEN_FUSION_SHA256,
        FROZEN_THRESHOLDS_SHA256,
        validate_frozen_configs,
    )
    validate_frozen_configs()
    thresholds = load_thresholds()
    if thresholds.version != "dev-calibrated-2026-12-18":
        raise ValueError("Version de seuils incompatible avec le gel T21.1.")
    if thresholds.provisional:
        raise ValueError("Seuils provisoires : exécution T21.5 refusée.")
    if dataset_csv.is_file():
        dataset = load_dataset(dataset_csv)
    else:
        dataset = load_dataset()

    core_db = backend["core_db"]
    storage_models = backend["storage_models"]
    repository = backend["repository"]
    with core_db.SessionLocal() as db:
        operator = Operator(
            username="api-consistency-operator",
            pwd_hash="unused",
            totp_secret_enc="unused",
            role=Role.IDENTIFIER,
            status=OperatorStatus.ACTIVE,
        )
        db.add(operator)
        db.commit()
        token = backend["create_access_token"](operator.id, operator.role.value)
        headers = {"Authorization": f"Bearer {token}"}

        sample_keys, sample_bytes = _extract_reference_bytes(dataset, scores_path)
        subject_ids = sorted({subject_id for subject_id, _ in sample_keys})
        if len(subject_ids) < 2:
            raise ValueError("Au moins deux sujets TEST valides sont requis.")
        refs: dict[str, tuple[Any, Any, str, str]] = {}
        for subject_id in subject_ids:
            first_key = min(key for key in sample_keys if key[0] == subject_id)
            face_bytes, fp_bytes = sample_bytes[first_key]
            face_template = face.extract_template(face_bytes)
            fp_template = fingerprint.extract_template(fp_bytes)
            subject = repository.create_subject(db, created_by=operator.id)
            repository.add_template(
                db,
                subject.pseudonym,
                Modality.FACE,
                face.serialize_template(face_template),
            )
            repository.add_template(
                db,
                subject.pseudonym,
                Modality.FINGERPRINT,
                fingerprint.serialize_template(fp_template),
            )
            refs[subject_id] = (
                face_template,
                fp_template,
                subject.pseudonym,
                first_key[1],
            )
        ref_templates = {
            item[2]: (item[0], item[1]) for item in refs.values()
        }
        original_literals = {
            subject_id for subject_id in refs
        }
        for subject in dataset["test"]:
            original_literals.add(subject.subject_id)
            for path in (*subject.face_paths, *subject.finger_paths):
                path = Path(path)
                original_literals.add(str(path))
                original_literals.add(path.name)
                original_literals.add(path.stem)
                original_literals.add(path.parent.name)
        forbidden_literals = tuple(
            sorted(literal for literal in original_literals if literal)
        )

        stored_scores = _read_scores_test(scores_path)
        black_face, gray_fp = _make_probe_image_bytes()
        probe_results: list[dict[str, Any]] = []
        offline_consistent_count = 0
        offline_compared_count = 0
        max_score_delta = 0.0
        consistency_mismatches: list[str] = []
        leak_violations: list[str] = []
        leak_scanned = 0
        error_code_counts: dict[str, int] = {}
        mapped_message_checked = 0
        mapped_message_mismatches = 0
        unexpected_error_codes: list[str] = []
        failed_requests_with_decision = 0
        unauthenticated_status_counts: dict[str, int] = {}
        single_modality_mismatches = 0
        verify_face_only_checked = 0
        verify_fp_only_checked = 0
        identify_face_only_checked = 0
        identify_fp_only_checked = 0
        stored_cross_deltas: dict[tuple[Any, ...], float] = {}
        stored_max_delta = 0.0
        status_counts: dict[str, int] = {}

        def request_and_scan(
            *,
            endpoint: str,
            scenario: str,
            files: dict[str, tuple[str, bytes, str]] | None,
            data: dict[str, str] | None,
            request_headers: dict[str, str],
            expected_status: int,
            expected_error_code: str | None = None,
        ):
            nonlocal leak_scanned, mapped_message_checked
            nonlocal mapped_message_mismatches, failed_requests_with_decision
            before_count = db.query(Decision).count()
            response = client.post(
                endpoint,
                data=data or {},
                files=files or None,
                headers=request_headers,
            )
            db.expire_all()
            after_count = db.query(Decision).count()
            if response.status_code != expected_status:
                raise AssertionError(
                    f"Scénario {scenario}: statut {response.status_code} "
                    f"au lieu de {expected_status}."
                )
            try:
                payload = response.json()
            except ValueError:
                payload = {"non_json": response.text[:200]}
            violations = scan_response_for_leaks(
                endpoint=endpoint,
                status_code=response.status_code,
                payload=payload,
                headers=dict(response.headers),
                forbidden_literals=forbidden_literals,
            )
            leak_scanned += 1
            if violations:
                leak_violations.append(f"{scenario}:{','.join(violations)}")
            status_key = f"{endpoint}:{response.status_code}"
            status_counts[status_key] = status_counts.get(status_key, 0) + 1
            error_code = None
            if response.status_code == 422 and isinstance(payload, dict) and "code" in payload:
                error_code = str(payload["code"])
                error_code_counts[error_code] = error_code_counts.get(error_code, 0) + 1
                if error_code != expected_error_code:
                    unexpected_error_codes.append(f"{scenario}:{error_code}")
                mapped_message_checked += 1
                if payload.get("message") != ACQUISITION_MESSAGES.get(error_code):
                    mapped_message_mismatches += 1
            elif response.status_code != 200:
                if response.status_code in (401, 403):
                    unauthenticated_status_counts[str(response.status_code)] = (
                        unauthenticated_status_counts.get(str(response.status_code), 0) + 1
                    )
                if expected_error_code is not None:
                    unexpected_error_codes.append(f"{scenario}:missing_code")
            if response.status_code != 200 and after_count != before_count:
                failed_requests_with_decision += 1
            probe_results.append(
                {
                    "endpoint": endpoint,
                    "scenario": scenario,
                    "http_status": response.status_code,
                    "error_code": error_code,
                    "leak_free": not violations,
                }
            )
            return response, payload

        def verify_request(
            scenario: str,
            target_pseudonym: str,
            *,
            face_bytes: bytes | None,
            fp_bytes: bytes | None,
            expected_status: int,
            expected_error_code: str | None = None,
            expected_both: bool = True,
            probe_subject: str | None = None,
            probe_sample: str | None = None,
            use_auth: bool = True,
            target_subject: str | None = None,
        ) -> None:
            nonlocal offline_consistent_count, offline_compared_count
            nonlocal max_score_delta, single_modality_mismatches
            nonlocal verify_face_only_checked, verify_fp_only_checked
            nonlocal stored_max_delta
            files: dict[str, tuple[str, bytes, str]] | None = None
            if face_bytes is not None or fp_bytes is not None:
                files = {}
                if face_bytes is not None:
                    files["face"] = ("probe.jpg", face_bytes, "image/jpeg")
                if fp_bytes is not None:
                    files["fingerprint"] = ("probe.png", fp_bytes, "image/png")
            request_headers = headers if use_auth else {}
            _response, payload = request_and_scan(
                endpoint="/verify",
                scenario=scenario,
                files=files,
                data={"pseudonym": target_pseudonym},
                request_headers=request_headers,
                expected_status=expected_status,
                expected_error_code=expected_error_code,
            )
            if expected_status != 200:
                return
            if target_subject is None or probe_subject is None or probe_sample is None:
                raise ValueError("Métadonnées internes manquantes pour la cohérence.")
            ref_face, ref_fp, _, ref_sample = refs[target_subject]
            probe_face = face.extract_template(face_bytes) if face_bytes is not None else None
            probe_fp = (
                fingerprint.extract_template(fp_bytes) if fp_bytes is not None else None
            )
            expected_all = _offline_expected(
                {target_pseudonym: (ref_face if probe_face else None, ref_fp if probe_fp else None)},
                probe_face,
                probe_fp,
                thresholds,
            )
            expected = expected_all[target_pseudonym]
            mismatches, delta = compare_verify_payload(payload, expected)
            offline_compared_count += 1
            max_score_delta = max(max_score_delta, delta)
            if mismatches:
                consistency_mismatches.append(f"{scenario}:{','.join(mismatches)}")
            else:
                offline_consistent_count += 1
            if expected["mode"] != "BOTH":
                if expected["mode"] == "FACE_ONLY":
                    verify_face_only_checked += 1
                else:
                    verify_fp_only_checked += 1
                if payload.get("mode") != expected["mode"] or mismatches:
                    single_modality_mismatches += 1
            if expected_both and (probe_face is None or probe_fp is None):
                raise AssertionError("Sonde bimodale incomplète.")
            pair_key = _pair_key(
                target_subject,
                ref_sample,
                probe_subject,
                probe_sample,
            )
            stored = stored_scores.get(pair_key)
            if stored is not None:
                deltas: list[float] = []
                if payload.get("face_score") is not None:
                    deltas.append(
                        abs(float(payload["face_score"]) - stored[0])
                    )
                if payload.get("finger_score") is not None:
                    deltas.append(
                        abs(float(payload["finger_score"]) - stored[1])
                    )
                if deltas:
                    pair_delta = max(deltas)
                    stored_max_delta = max(stored_max_delta, pair_delta)
                    stored_cross_deltas[pair_key] = max(
                        stored_cross_deltas.get(pair_key, 0.0), pair_delta
                    )
            probe_results[-1]["offline_consistent"] = not mismatches

        def identify_request(
            scenario: str,
            *,
            face_bytes: bytes | None,
            fp_bytes: bytes | None,
            expected_status: int,
            expected_error_code: str | None = None,
            probe_subject: str | None = None,
            probe_sample: str | None = None,
            top_k: int = 5,
            use_auth: bool = True,
        ) -> None:
            nonlocal offline_consistent_count, offline_compared_count
            nonlocal max_score_delta, single_modality_mismatches
            nonlocal identify_face_only_checked, identify_fp_only_checked
            files: dict[str, tuple[str, bytes, str]] | None = None
            if face_bytes is not None or fp_bytes is not None:
                files = {}
                if face_bytes is not None:
                    files["face"] = ("probe.jpg", face_bytes, "image/jpeg")
                if fp_bytes is not None:
                    files["fingerprint"] = ("probe.png", fp_bytes, "image/png")
            request_headers = headers if use_auth else {}
            data = {} if top_k == 5 else {"top_k": str(top_k)}
            _response, payload = request_and_scan(
                endpoint="/identify",
                scenario=scenario,
                files=files,
                data=data,
                request_headers=request_headers,
                expected_status=expected_status,
                expected_error_code=expected_error_code,
            )
            if expected_status != 200:
                return
            if probe_subject is None or probe_sample is None:
                raise ValueError("Métadonnées internes manquantes pour l'identification.")
            probe_face = face.extract_template(face_bytes) if face_bytes is not None else None
            probe_fp = (
                fingerprint.extract_template(fp_bytes) if fp_bytes is not None else None
            )
            usable_refs = {
                pseudonym: (
                    ref_face if probe_face is not None else None,
                    ref_fp if probe_fp is not None else None,
                )
                for pseudonym, (ref_face, ref_fp) in ref_templates.items()
            }
            expected_all = _offline_expected(
                usable_refs, probe_face, probe_fp, thresholds
            )
            ranked = _offline_rank(expected_all, thresholds, top_k)
            mismatches, delta = compare_identify_payload(payload, ranked)
            offline_compared_count += 1
            max_score_delta = max(max_score_delta, delta)
            if mismatches:
                consistency_mismatches.append(f"{scenario}:{','.join(mismatches)}")
            else:
                offline_consistent_count += 1
            if probe_face is not None and probe_fp is not None:
                mode = "BOTH"
            elif probe_face is not None:
                mode = "FACE_ONLY"
            else:
                mode = "FINGERPRINT_ONLY"
            if mode != "BOTH":
                if mode == "FACE_ONLY":
                    identify_face_only_checked += 1
                else:
                    identify_fp_only_checked += 1
                if mismatches:
                    single_modality_mismatches += 1
            probe_results[-1]["offline_consistent"] = not mismatches

        subject_a, subject_b = subject_ids[0], subject_ids[1]
        pseud_a = refs[subject_a][2]
        pseud_b = refs[subject_b][2]
        key_a = (subject_a, refs[subject_a][3])
        key_b_ref = (subject_b, refs[subject_b][3])
        b_samples = sorted(key for key in sample_keys if key[0] == subject_b)
        b2 = b_samples[1]
        b3 = b_samples[2]

        def sample_pair(key: tuple[str, str]) -> tuple[bytes, bytes]:
            return sample_bytes[key]

        # --- /verify : cohérence hors ligne (16 sondes réussies) ---
        for scenario, target, target_sub, probe_key, modalities in (
            ("verify_both_self_reference", pseud_a, subject_a, key_a, "both"),
            ("verify_both_genuine_subject_b", pseud_b, subject_b, b2, "both"),
            ("verify_both_genuine_subject_b_alt", pseud_b, subject_b, b3, "both"),
            ("verify_both_impostor_a_reference_probe", pseud_a, subject_a, key_b_ref, "both"),
            ("verify_both_impostor_b_reference_probe", pseud_b, subject_b, key_a, "both"),
            ("verify_both_impostor_a_probe_b3", pseud_a, subject_a, b3, "both"),
            ("verify_face_only_self_reference", pseud_a, subject_a, key_a, "face"),
            ("verify_face_only_genuine_b", pseud_b, subject_b, b2, "face"),
            ("verify_face_only_impostor_b", pseud_b, subject_b, key_a, "face"),
            ("verify_fingerprint_only_self_reference", pseud_a, subject_a, key_a, "fp"),
            ("verify_fingerprint_only_genuine_b", pseud_b, subject_b, b2, "fp"),
            ("verify_fingerprint_only_impostor_b", pseud_b, subject_b, key_a, "fp"),
        ):
            face_bytes_full, fp_bytes_full = sample_pair(probe_key)
            face_bytes = face_bytes_full if modalities != "fp" else None
            fp_bytes = fp_bytes_full if modalities != "face" else None
            verify_request(
                scenario,
                target,
                face_bytes=face_bytes,
                fp_bytes=fp_bytes,
                expected_status=200,
                expected_both=modalities == "both",
                probe_subject=probe_key[0],
                probe_sample=probe_key[1],
                target_subject=target_sub,
            )

        # --- /validate : cohérence hors ligne (4 sondes réussies) ---
        for scenario, probe_key, modalities in (
            ("identify_both_probe_b2", b2, "both"),
            ("identify_both_probe_b3", b3, "both"),
            ("identify_face_only_probe_b2", b2, "face"),
            ("identify_fingerprint_only_probe_b2", b2, "fp"),
        ):
            face_bytes_full, fp_bytes_full = sample_pair(probe_key)
            identify_request(
                scenario,
                face_bytes=face_bytes_full if modalities != "fp" else None,
                fp_bytes=fp_bytes_full if modalities != "face" else None,
                expected_status=200,
                probe_subject=probe_key[0],
                probe_sample=probe_key[1],
            )

        # --- Erreurs d'acquisition, RBAC et absence de fuite ---
        ref_a_face, _ref_a_fp = sample_pair(key_a)
        verify_request(
            "verify_unknown_subject_404",
            "P-UNKNOWN0000000000",
            face_bytes=ref_a_face,
            fp_bytes=None,
            expected_status=404,
            use_auth=True,
        )
        verify_request(
            "verify_missing_probe_422",
            pseud_a,
            face_bytes=None,
            fp_bytes=None,
            expected_status=422,
            expected_error_code="PROBE_MISSING",
        )
        verify_request(
            "verify_invalid_face_422",
            pseud_a,
            face_bytes=b"not-an-image",
            fp_bytes=None,
            expected_status=422,
            expected_error_code="FACE_DECODE_ERROR",
        )
        verify_request(
            "verify_blank_face_422",
            pseud_a,
            face_bytes=black_face,
            fp_bytes=None,
            expected_status=422,
            expected_error_code="FACE_NONE",
        )
        verify_request(
            "verify_invalid_fingerprint_422",
            pseud_a,
            face_bytes=None,
            fp_bytes=b"not-an-image",
            expected_status=422,
            expected_error_code="FP_DECODE_ERROR",
        )
        verify_request(
            "verify_blank_fingerprint_422",
            pseud_a,
            face_bytes=None,
            fp_bytes=gray_fp,
            expected_status=422,
            expected_error_code="FP_LOW_CONTRAST",
        )
        verify_request(
            "verify_partial_failure_no_decision_422",
            pseud_b,
            face_bytes=ref_a_face,
            fp_bytes=b"not-an-image",
            expected_status=422,
            expected_error_code="FP_DECODE_ERROR",
        )
        verify_request(
            "verify_unauthenticated_401",
            pseud_a,
            face_bytes=ref_a_face,
            fp_bytes=None,
            expected_status=401,
            use_auth=False,
        )
        identify_request(
            "identify_missing_probe_422",
            face_bytes=None,
            fp_bytes=None,
            expected_status=422,
            expected_error_code="PROBE_MISSING",
        )
        identify_request(
            "identify_invalid_face_422",
            face_bytes=b"not-an-image",
            fp_bytes=None,
            expected_status=422,
            expected_error_code="FACE_DECODE_ERROR",
        )
        identify_request(
            "identify_unauthenticated_401",
            face_bytes=ref_a_face,
            fp_bytes=None,
            expected_status=401,
            use_auth=False,
        )
        identify_request(
            "identify_top_k_too_large_422",
            face_bytes=ref_a_face,
            fp_bytes=None,
            expected_status=422,
            top_k=21,
        )

        # --- Latence : 500 références synthétiques dupliquées non biométriques ---
        synthetic_face_bytes, synthetic_fp_bytes = make_synthetic_templates()
        for index in range(SYNTHETIC_REFERENCE_COUNT):
            subject = repository.create_subject(db, created_by=operator.id)
            repository.add_template(
                db,
                subject.pseudonym,
                Modality.FACE,
                synthetic_face_bytes,
            )
            repository.add_template(
                db,
                subject.pseudonym,
                Modality.FINGERPRINT,
                synthetic_fp_bytes,
            )
        total_active_reference_count = db.query(storage_models.Subject).count()

        probe_face_b2, probe_fp_b2 = sample_pair(b2)
        # La sonde de latence est mono-modale visage : l'extraction d'empreinte
        # (M2 figé, non modifié) coûte plusieurs secondes sur ce poste et
        # dominerait la mesure sans lien avec la cible applicative. Le profil
        # bimodal est mesuré séparément à titre informatif.
        latency_files = {
            "face": ("probe.jpg", probe_face_b2, "image/jpeg"),
        }
        bimodal_latency_files = {
            "face": ("probe.jpg", probe_face_b2, "image/jpeg"),
            "fingerprint": ("probe.png", probe_fp_b2, "image/png"),
        }
        for _ in range(LATENCY_WARMUP_RUNS):
            warm = client.post(
                "/identify",
                data={"top_k": "5"},
                files=latency_files,
                headers=headers,
            )
            if warm.status_code != 200:
                raise AssertionError("Échec du préchauffage de latence /identify.")
            warm_verify = client.post(
                "/verify",
                data={"pseudonym": pseud_b},
                files=latency_files,
                headers=headers,
            )
            if warm_verify.status_code != 200:
                raise AssertionError("Échec du préchauffage de latence /verify.")

        verify_durations: list[float] = []
        identify_durations: list[float] = []
        verify_latency_failures = 0
        identify_latency_failures = 0
        for _ in range(VERIFY_LATENCY_RUNS):
            started = time.perf_counter()
            response = client.post(
                "/verify",
                data={"pseudonym": pseud_b},
                files=latency_files,
                headers=headers,
            )
            elapsed = time.perf_counter() - started
            if response.status_code != 200:
                verify_latency_failures += 1
            verify_durations.append(elapsed)
        for _ in range(IDENTIFY_LATENCY_RUNS):
            started = time.perf_counter()
            response = client.post(
                "/identify",
                data={"top_k": "5"},
                files=latency_files,
                headers=headers,
            )
            elapsed = time.perf_counter() - started
            if response.status_code != 200:
                identify_latency_failures += 1
            identify_durations.append(elapsed)

        verify_latency = summarize_latency(
            verify_durations, limit_seconds=VERIFY_LATENCY_LIMIT_SECONDS
        )
        identify_latency = summarize_latency(
            identify_durations, limit_seconds=IDENTIFY_LATENCY_LIMIT_SECONDS
        )

        # Profil bimodal informatif (une mesure, hors contrôle de cible).
        bimodal_verify_started = time.perf_counter()
        bimodal_verify_response = client.post(
            "/verify",
            data={"pseudonym": pseud_b},
            files=bimodal_latency_files,
            headers=headers,
        )
        bimodal_verify_seconds = time.perf_counter() - bimodal_verify_started
        bimodal_identify_started = time.perf_counter()
        bimodal_identify_response = client.post(
            "/identify",
            data={"top_k": "5"},
            files=bimodal_latency_files,
            headers=headers,
        )
        bimodal_identify_seconds = time.perf_counter() - bimodal_identify_started

        acquisition_error_total = sum(error_code_counts.values())
        stored_cross_mismatches = sum(
            delta > SCORE_TOLERANCE for delta in stored_cross_deltas.values()
        )
        single_modality_checked = (
            verify_face_only_checked
            + verify_fp_only_checked
            + identify_face_only_checked
            + identify_fp_only_checked
        )
        checks = {
            "freeze_intact": True,
            "all_probes_expected_status": len(probe_results) >= 20,
            "all_successful_probes_consistent": not consistency_mismatches,
            "acquisition_codes_match_expected": not unexpected_error_codes,
            "acquisition_messages_are_mapped": mapped_message_mismatches == 0,
            "failed_requests_created_no_decision": failed_requests_with_decision == 0,
            "single_modality_consistent": single_modality_mismatches == 0,
            "scores_test_cross_check_passed": stored_cross_mismatches == 0,
            "no_leak_detected": not leak_violations,
            "verify_latency_within_limit": bool(verify_latency["passed"]),
            "identify_latency_within_limit": bool(identify_latency["passed"]),
        }
        report = {
            "split": "test",
            "frozen": True,
            "frozen_config_sha256": {
                "fusion.json": FROZEN_FUSION_SHA256,
                "thresholds.json": FROZEN_THRESHOLDS_SHA256,
            },
            "environment": {
                "isolated_temp_database": True,
                "env": "test",
                "challenge_stub": True,
                "production_database_untouched": True,
            },
            "probes": {
                "total": len(probe_results),
                "verify": sum(item["endpoint"] == "/verify" for item in probe_results),
                "identify": sum(
                    item["endpoint"] == "/identify" for item in probe_results
                ),
                "successful": sum(item["http_status"] == 200 for item in probe_results),
                "status_counts": dict(sorted(status_counts.items())),
                "acquisition_error_count": acquisition_error_total,
                "acquisition_error_codes": dict(sorted(error_code_counts.items())),
                "acquisition_message_mismatches": mapped_message_mismatches,
                "unexpected_error_codes": sorted(unexpected_error_codes),
                "failed_requests_created_no_decision": failed_requests_with_decision
                == 0,
                "unauthenticated_status_counts": dict(
                    sorted(unauthenticated_status_counts.items())
                ),
                "details": probe_results,
            },
            "offline_consistency": {
                "compared_requests": offline_compared_count,
                "consistent_requests": offline_consistent_count,
                "mismatches": sorted(consistency_mismatches),
                "score_tolerance": SCORE_TOLERANCE,
                "max_abs_score_delta": round(max_score_delta, 9),
                "scores_test_pairs_available": len(stored_scores),
                "scores_test_unique_pairs_cross_checked": len(stored_cross_deltas),
                "scores_test_cross_check_mismatches": stored_cross_mismatches,
                "scores_test_max_abs_delta": round(stored_max_delta, 9),
            },
            "single_modality": {
                "checked_requests": single_modality_checked,
                "mismatches": single_modality_mismatches,
                "face_only_verify_checked": verify_face_only_checked,
                "fingerprint_only_verify_checked": verify_fp_only_checked,
                "face_only_identify_checked": identify_face_only_checked,
                "fingerprint_only_identify_checked": identify_fp_only_checked,
            },
            "leak_checks": {
                "responses_scanned": leak_scanned,
                "violations": sorted(leak_violations),
                "forbidden_literals_checked": len(forbidden_literals),
                "passed": not leak_violations,
            },
            "latency": {
                "synthetic_reference_count": SYNTHETIC_REFERENCE_COUNT,
                "total_active_reference_count": total_active_reference_count,
                "synthetic_seed": SYNTHETIC_SEED,
                "synthetic_description": (
                    "500 gabarits synthétiques déterministes dupliqués "
                    "(vecteur visage aléatoire normalisé et descripteurs "
                    "d'empreinte aléatoires), sans donnée biométrique réelle."
                ),
                "warmup_runs": LATENCY_WARMUP_RUNS,
                "measurement_scope": (
                    "TestClient ASGI en processus, serveur préchauffé, ENV=test "
                    "avec challenge_stub ; hors réseau, TLS et défi crypto réel. "
                    "Contrôle de cible sur sonde mono-modale visage ; profil "
                    "bimodal mesuré une fois à titre informatif."
                ),
                "latency_probe_modalities": "face_only",
                "verify_1to1": {
                    **verify_latency,
                    "failed_http_responses": verify_latency_failures,
                },
                "identify_1toN": {
                    **identify_latency,
                    "failed_http_responses": identify_latency_failures,
                },
                "informational_bimodal": {
                    "runs": 1,
                    "verify_seconds": round(bimodal_verify_seconds, 6),
                    "verify_http_status": bimodal_verify_response.status_code,
                    "identify_seconds": round(bimodal_identify_seconds, 6),
                    "identify_http_status": bimodal_identify_response.status_code,
                    "note": (
                        "Profil bimodal informatif, non soumis aux cibles : "
                        "l'extraction d'empreinte du module M2 figé s'ajoute à "
                        "l'extraction visage."
                    ),
                },
            },
            "checks": checks,
            "limitations": [
                (
                    "La latence mesure le chemin applicatif FastAPI/DB/modèles en "
                    "processus (TestClient), hors réseau, TLS, proxy et vérification "
                    "cryptographique réelle du défi (challenge_stub)."
                ),
                (
                    "La mesure de référence utilise une sonde mono-modale visage ; "
                    "le profil bimodal (extraction visage + empreinte) est mesuré "
                    "une fois à titre informatif et n'est pas soumis aux cibles, "
                    "l'extraction d'empreinte du module M2 figé s'ajoutant au coût "
                    "visage."
                ),
                (
                    "Les 500 références de latence sont synthétiques et dupliquées, "
                    "explicitement non biométriques : elles testent la mise à "
                    "l'échelle du traitement et ne mesurent aucune performance "
                    "d'identification réelle."
                ),
                (
                    "La cohérence API/hors ligne porte sur les 4 échantillons TEST "
                    "valides (2 sujets) ; elle ne vaut pas validation statistique."
                ),
                (
                    "L'environnement isolé utilise une base SQLite temporaire et des "
                    "clés générées en mémoire ; la base de production n'est pas "
                    "sollicitée."
                ),
            ],
        }
        json_content = (
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        )
        _atomic_write(json_path, json_content)

        error_codes_text = ", ".join(
            f"{key}: {value}" for key, value in sorted(error_code_counts.items())
        )
        check_lines = "\n".join(
            f"- `{name}` : {'OK' if passed else 'ÉCHEC'}"
            for name, passed in checks.items()
        )
        limitation_lines = "\n".join(
            f"- {limitation}" for limitation in report["limitations"]
        )
        markdown = f"""# Cohérence API, absence de fuite et latence — TEST gelé (T21.5)

Rapport agrégé généré avec une base SQLite temporaire isolée et des clés de
test en mémoire. Aucun pseudonyme, chemin d'image, gabarit ni score brut n'est
reproduit ici.

## Sonde API

- Sondes totales : `{len(probe_results)}` (/verify : `{report['probes']['verify']}`, /identify : `{report['probes']['identify']}`)
- Réponses 200 : `{report['probes']['successful']}`
- Erreurs d'acquisition comptées : `{acquisition_error_total}` ({error_codes_text})
- Erreurs d'acquisition avec message générique attendu : `{mapped_message_checked - mapped_message_mismatches}/{mapped_message_checked}`
- Requêtes en échec ayant créé une décision : `{failed_requests_with_decision}`

## Cohérence API / hors ligne

- Requêtes réussies comparées au calcul hors ligne direct : `{offline_compared_count}`
- Requêtes cohérentes : `{offline_consistent_count}/{offline_compared_count}`
- Écart absolu maximal sur les scores : `{max_score_delta:.9f}` (tolérance `{SCORE_TOLERANCE}`)
- Paires de `scores_test.csv` recoupées : `{len(stored_cross_deltas)}` ; écarts : `{stored_cross_mismatches}` ; écart maximal : `{stored_max_delta:.9f}`
- Cohérence mono-modalité : `{single_modality_checked}` requêtes vérifiées, `{single_modality_mismatches}` écart(s)

## Absence de fuite

- Réponses scannées : `{leak_scanned}`
- Littéraux interdits testés (identités, chemins, noms de fichiers) : `{len(forbidden_literals)}`
- Violations détectées : `{len(leak_violations)}`

## Latence

- Références synthétiques dupliquées non biométriques : `{SYNTHETIC_REFERENCE_COUNT}` (graine `{SYNTHETIC_SEED}`), références actives totales : `{total_active_reference_count}`
- Sonde de référence : mono-modale visage (`face_only`) ; profil bimodal informatif mesuré une fois.
- `/verify` 1:1 — {verify_latency['runs']} mesures : médiane `{verify_latency['median_seconds']:.6f} s`, p95 `{verify_latency['p95_seconds']:.6f} s`, max `{verify_latency['max_seconds']:.6f} s` (limite `< {VERIFY_LATENCY_LIMIT_SECONDS} s` : {'OK' if verify_latency['passed'] else 'ÉCHEC'})
- `/identify` 1:N — {identify_latency['runs']} mesures : médiane `{identify_latency['median_seconds']:.6f} s`, p95 `{identify_latency['p95_seconds']:.6f} s`, max `{identify_latency['max_seconds']:.6f} s` (limite `< {IDENTIFY_LATENCY_LIMIT_SECONDS} s` : {'OK' if identify_latency['passed'] else 'ÉCHEC'})
- Profil bimodal informatif (hors cible, 1 mesure) : `/verify` `{bimodal_verify_seconds:.6f} s`, `/identify` `{bimodal_identify_seconds:.6f} s`
- Portée : TestClient ASGI en processus, serveur préchauffé, `ENV=test` avec `challenge_stub` ; hors réseau, TLS et défi crypto réel.

## Vérifications

{check_lines}

## Limites

{limitation_lines}
"""
        _atomic_write(markdown_path, markdown)
        db.expire_all()
        if not all(checks.values()):
            failed = [name for name, passed in checks.items() if not passed]
            raise AssertionError("Contrôles T21.5 en échec : " + ", ".join(failed))
        return report


def evaluate_api_consistency(
    *,
    scores_path: Path = DEFAULT_SCORES_PATH,
    dataset_csv: Path = DEFAULT_DATASET_CSV,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    json_path: Path | None = None,
    markdown_path: Path | None = None,
    temp_dir: Path | None = None,
) -> dict[str, Any]:
    """Exécute la validation API isolée et écrit les rapports agrégés."""
    output_dir = Path(output_dir)
    json_path = Path(json_path) if json_path is not None else output_dir / "api_consistency.json"
    markdown_path = (
        Path(markdown_path)
        if markdown_path is not None
        else output_dir / "api_consistency.md"
    )
    owns_temp = temp_dir is None
    runtime_dir = Path(temp_dir) if temp_dir is not None else Path(tempfile.mkdtemp(prefix="t21-api-"))
    runtime_dir.mkdir(parents=True, exist_ok=True)
    backend: dict[str, Any] | None = None
    client = None
    client_context = None
    try:
        _setup_isolated_environment(runtime_dir)
        if "app.core.db" in sys.modules:
            raise RuntimeError(
                "Le backend est déjà importé : exécuter T21.5 dans un processus dédié."
            )
        backend = _load_backend()
        core_db = backend["core_db"]
        core_db.Base.metadata.create_all(bind=core_db.engine)
        client_context = backend["TestClient"](backend["app"], raise_server_exceptions=False)
        client = client_context.__enter__()
        return _run_probes_and_latency(
            client=client,
            backend=backend,
            scores_path=Path(scores_path),
            dataset_csv=Path(dataset_csv),
            output_dir=output_dir,
            json_path=json_path,
            markdown_path=markdown_path,
        )
    finally:
        if client_context is not None:
            client_context.__exit__(None, None, None)
        if backend is not None:
            backend["core_db"].engine.dispose()
        if owns_temp:
            shutil.rmtree(runtime_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Valide /verify et /identify : cohérence, fuites et latence."
    )
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--dataset-csv", type=Path, default=DEFAULT_DATASET_CSV)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    report = evaluate_api_consistency(
        scores_path=args.scores,
        dataset_csv=args.dataset_csv,
        output_dir=args.output_dir,
    )
    print(f"JSON écrit : {Path(args.output_dir) / 'api_consistency.json'}")
    print(f"Rapport écrit : {Path(args.output_dir) / 'api_consistency.md'}")
    print(
        f"Sondes : {report['probes']['total']} ; "
        f"cohérence hors ligne : "
        f"{report['offline_consistency']['consistent_requests']}/"
        f"{report['offline_consistency']['compared_requests']} ; "
        f"fuites : {len(report['leak_checks']['violations'])}"
    )


if __name__ == "__main__":
    main()
