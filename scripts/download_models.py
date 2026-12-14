"""Télécharge le modèle visage (buffalo_l) et vérifie l'intégrité des poids utilisés (T02/T25).

Usage :
    python scripts/download_models.py [--root ~/.insightface]

Seuls deux fichiers sont utilisés par le backend : la détection (``det_10g.onnx``) et la
reconnaissance ArcFace (``w600k_r50.onnx``). Leurs empreintes SHA-256 sont épinglées ici :
si elles changent (téléchargement corrompu, archive modifiée), le script échoue.
Les poids ne sont jamais versionnés dans Git (``models/`` et ``*.onnx`` sont ignorés).
"""

import argparse
import hashlib
import sys
from pathlib import Path

MODEL_NAME = "buffalo_l"
PINNED_SHA256 = {
    "det_10g.onnx": "5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91",
    "w600k_r50.onnx": "4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43",
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(model_dir: Path) -> list[str]:
    """Retourne la liste des problèmes (vide si tout est conforme)."""
    problems = []
    for filename, expected in PINNED_SHA256.items():
        path = model_dir / filename
        if not path.is_file():
            problems.append(f"{filename} : fichier absent")
        elif sha256_of(path) != expected:
            problems.append(f"{filename} : empreinte SHA-256 inattendue")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default="~/.insightface", help="dossier des modèles InsightFace")
    parser.add_argument("--check-only", action="store_true", help="ne rien télécharger, vérifier seulement")
    args = parser.parse_args()

    root = Path(args.root).expanduser()
    model_dir = root / "models" / MODEL_NAME

    if not args.check_only and verify(model_dir):
        # Import tardif : insightface est une dépendance lourde, absente du CI.
        from insightface.utils.storage import ensure_available

        print(f"Téléchargement de {MODEL_NAME} dans {root} ...")
        ensure_available("models", MODEL_NAME, root=str(root))

    problems = verify(model_dir)
    if problems:
        print("Modèle non conforme :", *problems, sep="\n  - ", file=sys.stderr)
        return 1
    print(f"Modèle {MODEL_NAME} présent et conforme ({model_dir}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
