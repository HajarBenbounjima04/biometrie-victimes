# backend/spikes/fingerprint/04_minutiae.py
from pathlib import Path

import cv2
import numpy as np
from fingerprint_feature_extractor import (
    MinutiaeFeature,
    extract_minutiae_features,
)

from sample_io import (
    SAMPLE_COUNT,
    find_sample_paths,
    get_data_dir,
    read_grayscale_image,
)


MAX_SAMPLE_COUNT = 30
MINUTIAE_THRESHOLD = 12
OUTPUT_DIR = Path(__file__).resolve().parent / "out"


def create_overlay(
    image: np.ndarray,
    terminations: list[MinutiaeFeature],
    bifurcations: list[MinutiaeFeature],
    sample_index: int,
) -> np.ndarray:
    overlay = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    height, width = image.shape

    for features, color in ((terminations, (0, 255, 0)), (bifurcations, (0, 0, 255))):
        for feature in features:
            row, col = int(feature.locX), int(feature.locY)
            if not (0 <= row < height and 0 <= col < width):
                raise RuntimeError(
                    f"Extractor returned an out-of-image point for sample {sample_index}."
                )
            cv2.circle(overlay, (col, row), 3, color, 1)
            cv2.circle(overlay, (col, row), 1, color, -1)

    return overlay


def main() -> None:
    data_dir = get_data_dir()
    candidates = find_sample_paths(data_dir, limit=MAX_SAMPLE_COUNT)
    sample_paths = (
        candidates
        if len(candidates) >= MAX_SAMPLE_COUNT
        else candidates[:SAMPLE_COUNT]
    )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    for sample_index, path in enumerate(sample_paths, start=1):
        image = read_grayscale_image(path, sample_index)
        terminations, bifurcations = extract_minutiae_features(
            image,
            spuriousMinutiaeThresh=10,
            invertImage=False,
            showResult=False,
            saveResult=False,
        )
        total = len(terminations) + len(bifurcations)
        results.append((sample_index, len(terminations), len(bifurcations), total))

        overlay = create_overlay(image, terminations, bifurcations, sample_index)
        output_path = OUTPUT_DIR / f"minutiae_overlay_{sample_index:02}.png"
        if not cv2.imwrite(str(output_path), overlay):
            raise RuntimeError(f"Could not save overlay for sample {sample_index}.")

    print("Sample | Terminations | Bifurcations | Total")
    print("-------|--------------|--------------|------")
    for sample_index, terminations, bifurcations, total in results:
        print(
            f"{sample_index:>6} | {terminations:>12} | "
            f"{bifurcations:>12} | {total:>5}"
        )

    qualified = sum(total >= MINUTIAE_THRESHOLD for _, _, _, total in results)
    percentage = 100 * qualified / len(results)
    print(
        f">= {MINUTIAE_THRESHOLD} minutiae: "
        f"{qualified}/{len(results)} ({percentage:.1f}%)"
    )
    print("Overlay colors: green = termination, red = bifurcation.")
    print(f"Overlays saved locally under {OUTPUT_DIR}.")


if __name__ == "__main__":
    main()
