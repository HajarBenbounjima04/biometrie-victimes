# eval/spikes/test_prepare_lfw_spike.py
# Lancer depuis la racine : pytest eval/spikes -q
"""Teste la sélection des paires LFW avec une arborescence synthétique (aucun téléchargement)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "prepare_lfw_spike.py"


def _load():
    spec = importlib.util.spec_from_file_location("prepare_lfw_spike", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_lfw(root: Path) -> None:
    layout = {"Ann_A": 3, "Bob_B": 2, "Cy_C": 1, "Di_D": 4, "Ed_E": 2, "Flo_F": 5, "Gus_G": 1}
    for person, n in layout.items():
        (root / person).mkdir(parents=True)
        for i in range(1, n + 1):
            (root / person / f"{person}_{i:04d}.jpg").write_bytes(b"\xff\xd8\xff fake")


def test_pick_pairs_copies_two_images_per_person(tmp_path):
    mod = _load()
    lfw, out = tmp_path / "lfw", tmp_path / "out"
    _fake_lfw(lfw)
    files = mod.pick_pairs(lfw, out, n_people=4)
    assert len(files) == 8
    names = sorted(f.stem.rsplit("_", 1)[0] for f in files)
    assert all(names.count(n) == 2 for n in set(names))
    assert not any(n in names for n in ("Cy-C", "Gus-G"))  # une seule image : jamais choisi
    assert all(f.exists() for f in files)


def test_pick_pairs_is_reproducible(tmp_path):
    mod = _load()
    lfw = tmp_path / "lfw"
    _fake_lfw(lfw)
    a = [f.name for f in mod.pick_pairs(lfw, tmp_path / "o1", n_people=3)]
    b = [f.name for f in mod.pick_pairs(lfw, tmp_path / "o2", n_people=3)]
    assert a == b
