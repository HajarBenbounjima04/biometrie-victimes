"""Validated loading of provisional or calibrated decision thresholds."""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DEFAULT_THRESHOLDS_PATH = Path(__file__).resolve().parents[2] / "config" / "thresholds.json"
AuditHook = Callable[[str, dict[str, str]], None]


def _finite_number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("threshold values must be finite numbers")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError("threshold values must be finite numbers") from exc
    if not math.isfinite(number):
        raise ValueError("threshold values must be finite numbers")
    return number


class Thresholds(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    t_low: float
    t_high: float
    delta: float
    single_modality_bump: float
    version: str = Field(min_length=1)
    provisional: bool

    @field_validator(
        "t_low",
        "t_high",
        "delta",
        "single_modality_bump",
        mode="before",
    )
    @classmethod
    def validate_finite_values(cls, value: Any) -> float:
        return _finite_number(value)

    @field_validator("version")
    @classmethod
    def validate_version(cls, value: str) -> str:
        version = value.strip()
        if not version:
            raise ValueError("threshold version must not be empty")
        return version

    @model_validator(mode="after")
    def validate_thresholds(self) -> Thresholds:
        if not 0.0 <= self.t_low < self.t_high <= 1.0:
            raise ValueError("thresholds must satisfy 0 <= t_low < t_high <= 1")
        if self.delta < 0.0:
            raise ValueError("delta must be non-negative")
        if self.single_modality_bump < 0.0:
            raise ValueError("single_modality_bump must be non-negative")
        return self


def load_thresholds(
    path: str | Path | None = None,
    *,
    audit_hook: AuditHook | None = None,
) -> Thresholds:
    """Load thresholds and optionally report their version through an audit hook."""
    thresholds_path = Path(path) if path is not None else DEFAULT_THRESHOLDS_PATH
    try:
        raw_thresholds = thresholds_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Decision thresholds not found: {thresholds_path}") from exc
    try:
        data = json.loads(raw_thresholds)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid decision thresholds JSON: {thresholds_path}") from exc
    thresholds = Thresholds.model_validate(data)
    if audit_hook is not None:
        audit_hook("THRESHOLDS_LOADED", {"version": thresholds.version})
    return thresholds
