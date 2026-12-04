"""Types de gabarit d'empreinte, sans stockage ni chiffrement."""

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class FingerprintTemplate:
    version: int
    keypoints_xy: np.ndarray = field(repr=False, compare=False)
    descriptors: np.ndarray = field(repr=False, compare=False)
    width: int
    height: int

    def __post_init__(self) -> None:
        keypoints_xy = np.asarray(self.keypoints_xy, dtype=np.float32)
        descriptors = np.asarray(self.descriptors, dtype=np.float32)

        if keypoints_xy.ndim != 2 or keypoints_xy.shape[1] != 2:
            raise ValueError("keypoints_xy must have shape (n, 2)")
        if descriptors.ndim != 2 or descriptors.shape[0] != keypoints_xy.shape[0]:
            raise ValueError("descriptors must have one row per keypoint")
        if not np.all(np.isfinite(keypoints_xy)) or not np.all(np.isfinite(descriptors)):
            raise ValueError("template features must contain only finite values")

        keypoints_xy = np.array(keypoints_xy, dtype=np.float32, copy=True)
        descriptors = np.array(descriptors, dtype=np.float32, copy=True)
        keypoints_xy.setflags(write=False)
        descriptors.setflags(write=False)
        object.__setattr__(self, "keypoints_xy", keypoints_xy)
        object.__setattr__(self, "descriptors", descriptors)
