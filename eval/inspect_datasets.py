# eval/inspect_datasets.py
"""Inspecte les jeux de données locaux (LFW et FVC Set B) sans copier d'images.

Lit ``DATA_DIR`` depuis l'environnement (ou le fichier ``.env`` à la racine),
parcourt les dossiers LFW et FVC Set B, vérifie la lisibilité des images avec
Pillow et affiche la distribution des sujets/doigts ayant au moins ``--min-samples``
échantillons (4 par défaut).
"""

from __future__ import annotations

import argparse
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, UnidentifiedImageError

try:
    from eval.config import (
        PROJECT_ROOT,
        read_data_dir_from_env_file,
        resolve_data_dir_path,
    )
except ImportError:
    from config import (  # type: ignore[no-redef]
        PROJECT_ROOT,
        read_data_dir_from_env_file,
        resolve_data_dir_path,
    )

FACE_EXTS = {".jpg", ".jpeg", ".png"}
FINGER_EXTS = {".tif", ".tiff", ".bmp", ".png"}
FVC_NAME_RE = re.compile(r"^(?P<finger_id>\d+)_(?P<sample>\d+)$")


def resolve_data_dir(explicit: Path | None = None, env_file: Path | None = None) -> Path:
    """Résout le chemin DATA_DIR depuis l'argument CLI, l'environnement ou .env.

    Un ``--data-dir`` explicite relatif suit la convention CLI du répertoire
    courant ; un ``DATA_DIR`` issu de l'environnement ou de ``.env`` est résolu
    relativement à ``PROJECT_ROOT``.
    """
    if explicit is not None:
        return explicit.expanduser().resolve()

    raw = os.environ.get("DATA_DIR", "").strip()
    if not raw:
        raw = read_data_dir_from_env_file(env_file)

    if not raw:
        raise SystemExit(
            "DATA_DIR est introuvable. Définissez DATA_DIR dans l'environnement, "
            "dans .env ou passez --data-dir."
        )

    data_dir = resolve_data_dir_path(raw, project_root=PROJECT_ROOT)
    assert data_dir is not None
    if not data_dir.is_dir():
        raise SystemExit(f"DATA_DIR n'est pas un dossier valide : {data_dir}")
    return data_dir


def find_lfw_root(data_dir: Path) -> Path:
    """Localise le dossier lfw_funneled (ou lfw) dans DATA_DIR."""
    for rel in ("lfw/lfw_funneled", "lfw_funneled", "lfw"):
        candidate = data_dir / rel
        if candidate.is_dir():
            return candidate
    raise SystemExit(f"Dossier LFW introuvable sous {data_dir}.")


def find_fvc_root(data_dir: Path) -> Path:
    """Localise le dossier racine contenant les sous-ensembles FVC Set B."""
    for rel in ("fvc", "."):
        candidate = data_dir / rel
        if candidate.is_dir() and any(
            d.is_dir() and "FVC" in d.name.upper() for d in candidate.iterdir()
        ):
            return candidate
    raise SystemExit(f"Dossier FVC Set B introuvable sous {data_dir}.")


def check_image_readable(path: Path) -> tuple[bool, tuple[int, int] | None]:
    """Vérifie qu'une image est lisible et retourne (ok, (largeur, hauteur))."""
    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            size = img.size
            img.load()
        return True, size
    except (OSError, UnidentifiedImageError, ValueError):
        return False, None


def inspect_lfw(lfw_root: Path, min_samples: int) -> dict[str, object]:
    """Inspecte les personnes et images LFW."""
    counts: list[int] = []
    unreadable: list[Path] = []
    sizes: Counter[tuple[int, int]] = Counter()
    total_images = 0

    for person_dir in sorted(d for d in lfw_root.iterdir() if d.is_dir()):
        valid_for_person = 0
        for img_path in sorted(person_dir.iterdir()):
            if not img_path.is_file() or img_path.suffix.lower() not in FACE_EXTS:
                continue
            total_images += 1
            ok, size = check_image_readable(img_path)
            if ok and size is not None:
                valid_for_person += 1
                sizes[size] += 1
            else:
                unreadable.append(img_path)
        counts.append(valid_for_person)

    dist = Counter(counts)
    eligible = sum(1 for c in counts if c >= min_samples)
    return {
        "root": lfw_root,
        "total_subjects": len(counts),
        "total_images": total_images,
        "unreadable": unreadable,
        "eligible_subjects": eligible,
        "distribution": dist,
        "sizes": sizes,
    }


def inspect_fvc(fvc_root: Path, min_samples: int) -> dict[str, object]:
    """Inspecte les sous-ensembles FVC Set B et compte les doigts valides."""
    fingers: dict[str, int] = defaultdict(int)
    unreadable: list[Path] = []
    sizes: Counter[tuple[int, int]] = Counter()
    subsets_found: list[str] = []
    total_images = 0

    for subset_dir in sorted(d for d in fvc_root.iterdir() if d.is_dir()):
        if "FVC" not in subset_dir.name.upper():
            continue
        subsets_found.append(subset_dir.name)
        for img_path in sorted(subset_dir.rglob("*")):
            if not img_path.is_file() or img_path.suffix.lower() not in FINGER_EXTS:
                continue
            match = FVC_NAME_RE.match(img_path.stem)
            if not match:
                continue
            total_images += 1
            finger_key = f"{subset_dir.name}:{match.group('finger_id')}"
            ok, size = check_image_readable(img_path)
            if ok and size is not None:
                fingers[finger_key] += 1
                sizes[size] += 1
            else:
                unreadable.append(img_path)

    dist = Counter(fingers.values())
    eligible = sum(1 for c in fingers.values() if c >= min_samples)
    return {
        "root": fvc_root,
        "subsets": subsets_found,
        "total_fingers": len(fingers),
        "total_images": total_images,
        "unreadable": unreadable,
        "eligible_fingers": eligible,
        "distribution": dist,
        "sizes": sizes,
    }


def print_report(lfw: dict[str, object], fvc: dict[str, object], min_samples: int) -> None:
    """Affiche un rapport synthétique d'inventaire."""
    print("=== Rapport d'inspection des jeux de données ===")
    print(f"Seuil d'éligibilité : >= {min_samples} échantillons lisibles\n")

    print("[Visage - LFW]")
    print(f"  Dossier            : {lfw['root']}")
    print(f"  Personnes totales  : {lfw['total_subjects']}")
    print(f"  Images totales     : {lfw['total_images']}")
    print(f"  Images illisibles  : {len(lfw['unreadable'])}")
    print(f"  Personnes >= {min_samples}     : {lfw['eligible_subjects']}")
    lfw_sizes = ", ".join(f"{w}x{h} ({n})" for (w, h), n in lfw["sizes"].most_common(5))
    print(f"  Tailles principales: {lfw_sizes or 'aucune'}")
    lfw_dist = ", ".join(f"{k}:{v}" for k, v in sorted(lfw["distribution"].items())[:8])
    print(f"  Distribution (nb_img:personnes) : {lfw_dist}\n")

    print("[Empreintes - FVC Set B]")
    print(f"  Dossier            : {fvc['root']}")
    print(f"  Sous-ensembles ({len(fvc['subsets'])}) : {', '.join(fvc['subsets'])}")
    print(f"  Doigts totaux      : {fvc['total_fingers']}")
    print(f"  Images totales     : {fvc['total_images']}")
    print(f"  Images illisibles  : {len(fvc['unreadable'])}")
    print(f"  Doigts >= {min_samples}        : {fvc['eligible_fingers']}")
    fvc_sizes = ", ".join(f"{w}x{h} ({n})" for (w, h), n in fvc["sizes"].most_common(5))
    print(f"  Tailles principales: {fvc_sizes or 'aucune'}")
    fvc_dist = ", ".join(f"{k}:{v}" for k, v in sorted(fvc["distribution"].items()))
    print(f"  Distribution (nb_img:doigts)    : {fvc_dist}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspecte LFW et FVC Set B dans DATA_DIR.")
    parser.add_argument("--data-dir", type=Path, default=None, help="Chemin vers DATA_DIR.")
    parser.add_argument(
        "--min-samples",
        type=int,
        default=4,
        help="Nombre minimal d'échantillons lisibles requis (défaut: 4).",
    )
    args = parser.parse_args()

    data_dir = resolve_data_dir(args.data_dir)
    lfw_root = find_lfw_root(data_dir)
    fvc_root = find_fvc_root(data_dir)

    lfw_stats = inspect_lfw(lfw_root, args.min_samples)
    fvc_stats = inspect_fvc(fvc_root, args.min_samples)
    print_report(lfw_stats, fvc_stats, args.min_samples)


if __name__ == "__main__":
    main()
