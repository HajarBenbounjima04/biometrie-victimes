# eval/spikes/t02_spike_face.py
"""T02 - Spike : InsightFace est-il installable et produit-il un embedding 512-d ?

Critère de validation (planning) : embedding 512-d produit, sinon repli DeepFace décidé.
Usage (depuis la racine du dépôt, venv avec requirements-face.txt installé) :
    python eval/spikes/t02_spike_face.py --images datasets/lfw_spike --report Docs/T02_spike_face.md
Les images sont nommées <personne>_<n>.jpg : les paires de même personne sont les paires
« genuines », toutes les autres sont « impostors ». Aucun chiffre n'est inventé : le rapport
n'est écrit qu'à partir de cette exécution.
"""

import argparse
import itertools
import platform
import statistics
import sys
import time
from importlib import metadata
from pathlib import Path

import cv2
import numpy as np

EXTS = {".jpg", ".jpeg", ".png"}


def version(pkg: str) -> str:
    try:
        return metadata.version(pkg)
    except metadata.PackageNotFoundError:
        return "absent"


def person_of(path: Path) -> str:
    return path.stem.rsplit("_", 1)[0]


def load_model(det_size: int):
    from insightface.app import FaceAnalysis

    t0 = time.perf_counter()
    app = FaceAnalysis(
        name="buffalo_l",
        allowed_modules=["detection", "recognition"],
        providers=["CPUExecutionProvider"],
    )
    app.prepare(ctx_id=-1, det_size=(det_size, det_size))
    return app, time.perf_counter() - t0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", type=Path, default=Path("datasets/lfw_spike"))
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--det-size", type=int, default=640)
    parser.add_argument("--min-ok", type=int, default=9, help="images exploitables requises")
    args = parser.parse_args()

    files = sorted(p for p in args.images.glob("*") if p.suffix.lower() in EXTS)
    if not files:
        print(f"Aucune image dans {args.images}. Lancez d'abord prepare_lfw_spike.py")
        return 2

    try:
        app, load_s = load_model(args.det_size)
    except Exception as exc:  # import ou téléchargement des poids impossible -> repli
        print(f"ECHEC chargement InsightFace : {type(exc).__name__}: {exc}")
        print("DECISION : activer le repli DeepFace (voir Docs/T02_spike_face.md).")
        return 1
    print(f"Modèle chargé en {load_s:.1f} s")

    rows, embeddings, multi = [], {}, []
    for path in files:
        img = cv2.imread(str(path))
        if img is None:
            rows.append((path.name, "illisible", "-", "-", "-", "-"))
            continue
        t0 = time.perf_counter()
        faces = app.get(img)
        ms = (time.perf_counter() - t0) * 1000
        if len(faces) == 0:
            rows.append((path.name, "aucun visage", "-", "-", "-", f"{ms:.0f}"))
            continue
        # Spike : on garde le plus grand visage. La règle « un seul visage » est un contrôle
        # qualité de T08 (rejet), pas un critère d'installation du modèle.
        f = max(faces, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]))
        emb = np.asarray(f.embedding, dtype=np.float64)
        w, h = int(f.bbox[2] - f.bbox[0]), int(f.bbox[3] - f.bbox[1])
        embeddings[path] = emb / np.linalg.norm(emb)
        status = "ok" if len(faces) == 1 else f"ok ({len(faces)} visages, plus grand retenu)"
        if len(faces) > 1:
            multi.append(path.name)
        rows.append((path.name, status, f"{emb.shape[0]}-d", f"{w}x{h}", f"{f.det_score:.2f}", f"{ms:.0f}"))

    genuine, impostor = [], []
    for a, b in itertools.combinations(embeddings, 2):
        score = float(np.dot(embeddings[a], embeddings[b]))
        (genuine if person_of(a) == person_of(b) else impostor).append(score)

    ok = sum(1 for r in rows if r[1].startswith("ok") and r[2] == "512-d")
    verdict_pass = ok >= args.min_ok

    lines = [
        "# T02 - Spike modèle visage (InsightFace)",
        "",
        "Rapport généré par `eval/spikes/t02_spike_face.py` (résultats de l'exécution, non éditables).",
        "",
        f"- Python {platform.python_version()} - {platform.system()} {platform.machine()}",
        f"- insightface {version('insightface')} - onnxruntime {version('onnxruntime')} "
        f"- opencv {version('opencv-python-headless')} - numpy {version('numpy')}",
        "- Modèle : buffalo_l (détection + ArcFace), CPU. Licence des poids : ❓ à vérifier "
        "(usage recherche) avant toute autre utilisation.",
        f"- Chargement du modèle : {load_s:.1f} s",
        "",
        "| Image | Détection | Embedding | Visage (px) | Score détecteur | Temps (ms) |",
        "|---|---|---|---|---|---|",
    ]
    lines += [f"| {' | '.join(r)} |" for r in rows]
    lines += ["", f"Embeddings 512-d produits : **{ok}/{len(files)}** (seuil de réussite : {args.min_ok})."]
    if multi:
        lines += [
            "",
            f"Images contenant plusieurs visages ({len(multi)}) : {', '.join(multi)}. "
            "Le module T08 les rejette (règle « un seul visage », cahier IV.2) ; pour l'évaluation "
            "(T18/T21), la politique à adopter pour ces images LFW reste à décider et à documenter.",
        ]
    if genuine and impostor:
        lines += [
            "",
            f"Similarité cosinus - genuines (n={len(genuine)}) : "
            f"min {min(genuine):.3f} / moyenne {statistics.mean(genuine):.3f} / max {max(genuine):.3f}",
            f"Similarité cosinus - impostors (n={len(impostor)}) : "
            f"min {min(impostor):.3f} / moyenne {statistics.mean(impostor):.3f} / max {max(impostor):.3f}",
            "",
            "Ces chiffres portent sur très peu d'images : ils valident le fonctionnement, "
            "pas la performance (FAR/FRR/EER = T18/T21).",
        ]
    lines += [
        "",
        "## Décision",
        "",
        "**InsightFace retenu pour la V1.**"
        if verdict_pass
        else "**Critère non atteint : activer le repli DeepFace (ArcFace) et le documenter.**",
    ]
    text = "\n".join(lines) + "\n"
    print(text)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text, encoding="utf-8")
        print(f"Rapport écrit : {args.report}")
    return 0 if verdict_pass else 1


if __name__ == "__main__":
    sys.exit(main())
