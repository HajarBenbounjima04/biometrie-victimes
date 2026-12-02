# backend/spikes/fingerprint/02_load_samples.py
from sample_io import (
    find_sample_paths,
    get_data_dir,
    read_grayscale_image,
)


def main() -> None:
    data_dir = get_data_dir()
    sample_paths = find_sample_paths(data_dir)

    for index, path in enumerate(sample_paths, start=1):
        image = read_grayscale_image(path, index)
        print(
            f"Sample {index}: shape={image.shape}, dtype={image.dtype}, "
            f"range=[{int(image.min())}, {int(image.max())}]"
        )

    print(f"Loaded {len(sample_paths)} images in grayscale; paths were not printed.")


if __name__ == "__main__":
    main()
