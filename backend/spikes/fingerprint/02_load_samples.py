# backend/spikes/fingerprint/02_load_samples.py
import os
from pathlib import Path

import cv2


SAMPLE_COUNT = 10
IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff"}


def get_data_dir() -> Path:
    value = os.environ.get("DATA_DIR")
    if value is None or not value.strip():
        raise RuntimeError("Set DATA_DIR to the local fingerprint dataset directory.")

    data_dir = Path(value).expanduser()
    if not data_dir.is_dir():
        raise NotADirectoryError(f"DATA_DIR is not an existing directory: {data_dir}")
    return data_dir


def find_sample_paths(data_dir: Path) -> list[Path]:
    image_paths = sorted(
        (
            path
            for path in data_dir.rglob("*")
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        ),
        key=lambda path: path.relative_to(data_dir).as_posix().casefold(),
    )
    if len(image_paths) < SAMPLE_COUNT:
        raise RuntimeError(
            f"Found {len(image_paths)} supported images under DATA_DIR; "
            f"at least {SAMPLE_COUNT} are required."
        )
    return image_paths[:SAMPLE_COUNT]


def main() -> None:
    data_dir = get_data_dir()
    sample_paths = find_sample_paths(data_dir)

    for index, path in enumerate(sample_paths, start=1):
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise RuntimeError(
                f"OpenCV could not decode selected sample {index} "
                f"(file type {path.suffix.lower()})."
            )
        print(
            f"Sample {index}: shape={image.shape}, dtype={image.dtype}, "
            f"range=[{int(image.min())}, {int(image.max())}]"
        )

    print(f"Loaded {len(sample_paths)} images in grayscale; paths were not printed.")


if __name__ == "__main__":
    main()
