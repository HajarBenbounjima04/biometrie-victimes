# eval/spikes/prepare_lfw_spike.py
"""Prépare 10 images LFW (5 personnes x 2 photos) dans datasets/lfw_spike/ pour le spike T02.

Lit directement les fichiers du dossier LFW (un sous-dossier par personne) : aucune image
n'est chargée en mémoire, on copie seulement 10 fichiers.

Usage (depuis la racine du dépôt) :
    python eval/spikes/prepare_lfw_spike.py
    python eval/spikes/prepare_lfw_spike.py --lfw-dir ~/lfw_raw/lfw

Sans --lfw-dir, le script cherche le dossier téléchargé par scikit-learn
(~/scikit_learn_data/lfw_home/lfw_funneled). Le dossier datasets/ est ignoré par Git :
ne jamais versionner d'images LFW.
"""

import argparse
import random
import re
import shutil
from pathlib import Path

IMG_EXTS = {".jpg", ".jpeg", ".png"}
DEFAULT_CANDIDATES = [
    Path("~/scikit_learn_data/lfw_home/lfw_funneled").expanduser(),
    Path("~/scikit_learn_data/lfw_home/lfw").expanduser(),
    Path("~/lfw_raw/lfw").expanduser(),
]


def find_lfw_dir(explicit: Path | None) -> Path:
    candidates = [explicit.expanduser()] if explicit else DEFAULT_CANDIDATES
    for c in candidates:
        if c.is_dir():
            return c
    raise SystemExit(
        "Dossier LFW introuvable. Essayé : " + ", ".join(str(c) for c in candidates)
        + "\nIndiquez-le avec --lfw-dir."
    )


def pick_pairs(lfw_dir: Path, out_dir: Path, n_people: int = 5, seed: int = 42) -> list[Path]:
    """Copie 2 images par personne (n_people personnes tirées avec une graine fixe)."""
    people = sorted(
        d for d in lfw_dir.iterdir()
        if d.is_dir() and sum(1 for f in d.iterdir() if f.suffix.lower() in IMG_EXTS) >= 2
    )
    if len(people) < n_people:
        raise SystemExit(f"Seulement {len(people)} personnes avec >= 2 images dans {lfw_dir}.")

    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for person in sorted(rng.sample(people, n_people)):
        name = re.sub(r"[^A-Za-z0-9]+", "-", person.name).strip("-")
        images = sorted(f for f in person.iterdir() if f.suffix.lower() in IMG_EXTS)
        for n, src in enumerate(rng.sample(images, 2), start=1):
            dst = out_dir / f"{name}_{n}{src.suffix.lower()}"
            shutil.copyfile(src, dst)
            written.append(dst)
    return written


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lfw-dir", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=Path("datasets/lfw_spike"))
    parser.add_argument("--people", type=int, default=5)
    args = parser.parse_args()

    lfw_dir = find_lfw_dir(args.lfw_dir)
    print(f"Source LFW : {lfw_dir}")
    files = pick_pairs(lfw_dir, args.out, args.people)
    for f in files:
        print(f)
    print(f"{len(files)} images écrites dans {args.out}")


if __name__ == "__main__":
    main()
