# backend/spikes/fingerprint/03_enhance.py
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from fingerprint_enhancer import enhance_fingerprint

from sample_io import (
    SAMPLE_COUNT,
    find_sample_paths,
    get_data_dir,
    read_grayscale_image,
)


SMALL_IMAGE_MAX_SIDE = 128
UPSCALE_FACTORS = (2, 3)
SAMPLES_PER_SHEET = 5
OUTPUT_DIR = Path(__file__).resolve().parent / "out"


def enhance_variants(image: np.ndarray) -> list[tuple[int, np.ndarray, np.ndarray]]:
    height, width = image.shape
    max_side = max(height, width)
    factors = (1, *UPSCALE_FACTORS) if max_side <= SMALL_IMAGE_MAX_SIDE else (1,)
    variants = []

    for factor in factors:
        if factor == 1:
            before = image
        else:
            before = cv2.resize(
                image,
                None,
                fx=factor,
                fy=factor,
                interpolation=cv2.INTER_CUBIC,
            )

        after = enhance_fingerprint(before)
        if not isinstance(after, np.ndarray) or after.shape != before.shape:
            raise RuntimeError(
                f"Enhancer returned an unexpected result for scale {factor}x."
            )
        variants.append((factor, before, after))

    return variants


def to_display_image(image: np.ndarray) -> np.ndarray:
    if image.dtype == np.bool_:
        return image.astype(np.uint8) * 255
    return image


def save_contact_sheet(
    samples: list[tuple[int, list[tuple[int, np.ndarray, np.ndarray]]]],
    sheet_number: int,
) -> Path:
    max_columns = 2 * (1 + len(UPSCALE_FACTORS))
    figure, axes = plt.subplots(
        len(samples),
        max_columns,
        figsize=(max_columns * 2.5, len(samples) * 2.5),
        squeeze=False,
    )

    for row_index, (sample_index, variants) in enumerate(samples):
        column = 0
        for factor, before, after in variants:
            for label, image in (("Avant", before), ("Après", after)):
                axis = axes[row_index, column]
                axis.imshow(
                    to_display_image(image),
                    cmap="gray",
                    vmin=0,
                    vmax=255,
                    interpolation="nearest",
                )
                title = f"{label} ×{factor}"
                if column == 0:
                    title = f"Sample {sample_index}\n{title}"
                axis.set_title(title)
                axis.axis("off")
                column += 1

        for axis in axes[row_index, column:]:
            axis.axis("off")

    figure.tight_layout()
    output_path = OUTPUT_DIR / f"enhancement_comparison_{sheet_number:02}.png"
    figure.savefig(output_path, dpi=150)
    plt.close(figure)
    return output_path


def main() -> None:
    data_dir = get_data_dir()
    sample_paths = find_sample_paths(data_dir)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for batch_start in range(0, SAMPLE_COUNT, SAMPLES_PER_SHEET):
        samples = []
        batch_paths = sample_paths[batch_start : batch_start + SAMPLES_PER_SHEET]

        for offset, path in enumerate(batch_paths, start=1):
            sample_index = batch_start + offset
            image = read_grayscale_image(path, sample_index)
            variants = enhance_variants(image)
            scales = ", ".join(f"{factor}x" for factor, _, _ in variants)
            output_types = ", ".join(
                f"{factor}x:{after.dtype}[{int(after.min())}, {int(after.max())}]"
                for factor, _, after in variants
            )
            print(
                f"Sample {sample_index}: shape={image.shape}, "
                f"dtype={image.dtype}, tested scales={scales}, "
                f"output dtype/range={output_types}"
            )
            samples.append((sample_index, variants))

        sheet_number = batch_start // SAMPLES_PER_SHEET + 1
        output_path = save_contact_sheet(samples, sheet_number)
        print(f"Saved contact sheet {sheet_number}: {output_path.name}")

    print(f"Enhanced {len(sample_paths)} images; outputs are local under {OUTPUT_DIR}.")


if __name__ == "__main__":
    main()
