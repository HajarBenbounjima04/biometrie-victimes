# backend/spikes/fingerprint/01_inspect_apis.py
from importlib import import_module
from importlib.metadata import version


MODULES = (
    ("fingerprint_enhancer", "fingerprint-enhancer"),
    ("fingerprint_feature_extractor", "fingerprint-feature-extractor"),
)


def main() -> None:
    for module_name, distribution_name in MODULES:
        module = import_module(module_name)
        print(f"\n{'=' * 80}\n{module_name}")
        print(f"Distribution version: {version(distribution_name)}")
        print(f"Module __version__: {getattr(module, '__version__', '<not exposed>')}")
        print(f"dir({module_name}):")
        print(dir(module))
        print(f"\nhelp({module_name}):")
        help(module)


if __name__ == "__main__":
    main()
