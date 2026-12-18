"""Validated loading of fusion weights and modality score bounds."""

from __future__ import annotations

import json
import math
from datetime import date as Date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "fusion.json"


def _finite_number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("configuration values must be finite numbers")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError("configuration values must be finite numbers") from exc
    if not math.isfinite(number):
        raise ValueError("configuration values must be finite numbers")
    return number


class FusionWeights(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    face: float
    fingerprint: float

    @field_validator("face", "fingerprint", mode="before")
    @classmethod
    def validate_finite_weights(cls, value: Any) -> float:
        return _finite_number(value)

    @model_validator(mode="after")
    def validate_weight_range(self) -> FusionWeights:
        if not 0.0 <= self.face <= 1.0 or not 0.0 <= self.fingerprint <= 1.0:
            raise ValueError("fusion weights must be between 0 and 1")
        return self


class FusionTuningMetadata(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    date: Date
    seed: int = Field(ge=0)
    dev_size: int = Field(gt=0)
    dev_samples: int = Field(gt=0)
    genuine_pairs: int = Field(gt=0)
    impostor_pairs: int = Field(gt=0)
    total_pairs: int = Field(gt=0)
    split: Literal["dev"]
    dev_only: bool
    low_sample_size: bool
    production_ready: bool
    limitations: str

    @field_validator("limitations")
    @classmethod
    def validate_limitations(cls, value: str) -> str:
        limitations = value.strip()
        if not limitations:
            raise ValueError("tuning limitations must not be empty")
        return limitations

    @model_validator(mode="after")
    def validate_tuning_metadata(self) -> FusionTuningMetadata:
        if self.split != "dev" or not self.dev_only:
            raise ValueError("fusion tuning metadata must be dev-only")
        if self.production_ready:
            raise ValueError("dev-tuned fusion configuration must not be production-ready")
        if self.total_pairs != self.genuine_pairs + self.impostor_pairs:
            raise ValueError("total_pairs must equal genuine_pairs + impostor_pairs")
        if self.dev_size != self.total_pairs:
            raise ValueError("dev_size must equal total_pairs")
        return self


class FusionConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    weights: FusionWeights
    face_min: float
    face_max: float
    fp_min: float
    fp_max: float
    version: str = Field(min_length=1)
    provisional: bool
    tuning: FusionTuningMetadata | None = None

    @field_validator("face_min", "face_max", "fp_min", "fp_max", mode="before")
    @classmethod
    def validate_finite_bounds(cls, value: Any) -> float:
        return _finite_number(value)

    @field_validator("version")
    @classmethod
    def validate_version(cls, value: str) -> str:
        version = value.strip()
        if not version:
            raise ValueError("fusion config version must not be empty")
        return version

    @model_validator(mode="after")
    def validate_config(self) -> FusionConfig:
        weight_sum = self.weights.face + self.weights.fingerprint
        if not math.isclose(weight_sum, 1.0, rel_tol=0.0, abs_tol=1e-6):
            raise ValueError("fusion weights must sum to 1")
        if self.face_min >= self.face_max:
            raise ValueError("face_max must be greater than face_min")
        if self.fp_min >= self.fp_max:
            raise ValueError("fp_max must be greater than fp_min")
        return self


def load_fusion_config(path: str | Path | None = None) -> FusionConfig:
    """Load fusion configuration from the given path or the backend default."""
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    try:
        raw_config = config_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Fusion configuration not found: {config_path}") from exc
    try:
        data = json.loads(raw_config)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid fusion configuration JSON: {config_path}") from exc
    return FusionConfig.model_validate(data)
