# backend/spikes/face/01_inspect_api.py
"""T02 : relève l'API réellement installée d'InsightFace (ne pas coder de mémoire).

Usage (environnement du spike, sans modèle téléchargé) :
    python backend/spikes/face/01_inspect_api.py
"""

import inspect
from importlib.metadata import version

import insightface
from insightface.app import FaceAnalysis
from insightface.app.common import Face
from insightface.model_zoo.arcface_onnx import ArcFaceONNX
from insightface.model_zoo.scrfd import SCRFD

TARGETS = (
    ("FaceAnalysis.__init__", FaceAnalysis.__init__),
    ("FaceAnalysis.prepare", FaceAnalysis.prepare),
    ("FaceAnalysis.get", FaceAnalysis.get),
    ("SCRFD.detect", SCRFD.detect),
    ("ArcFaceONNX.get", ArcFaceONNX.get),
)


def main() -> None:
    print(f"insightface {version('insightface')} (module {insightface.__version__})")
    print(f"onnxruntime {version('onnxruntime')}")
    for label, target in TARGETS:
        print(f"\n--- {label}{inspect.signature(target)}")
    print("\n--- Face (attributs documentés par le code source)")
    print(inspect.getsource(Face).split("def ", 1)[0].strip())


if __name__ == "__main__":
    main()
