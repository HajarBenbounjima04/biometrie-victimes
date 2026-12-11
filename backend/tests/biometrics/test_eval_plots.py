"""Tests de génération des courbes d'évaluation biométrique."""

import csv
import importlib
import sys
from pathlib import Path

import pytest
from matplotlib.figure import Figure

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

plotter = importlib.import_module("eval.plots")
plot_evaluation_curves = plotter.plot_evaluation_curves


def _write_scores(path: Path, rows: list[dict[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as scores_file:
        writer = csv.DictWriter(
            scores_file,
            fieldnames=["label", "face_score", "fp_score"],
        )
        writer.writeheader()
        writer.writerows(rows)
    return path


def _score_rows() -> list[dict[str, object]]:
    return [
        {"label": "genuine", "face_score": 0.9, "fp_score": 0.8},
        {"label": "genuine", "face_score": 0.8, "fp_score": 0.7},
        {"label": "impostor", "face_score": 0.2, "fp_score": 0.3},
        {"label": "impostor", "face_score": 0.1, "fp_score": 0.2},
    ]


def test_plots_include_all_modalities_and_save_png_at_150_dpi(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", _score_rows())
    figures_dir = tmp_path / "figures"
    saved_figures: dict[str, dict[str, object]] = {}
    original_savefig = Figure.savefig

    def savefig_spy(
        figure: Figure,
        filename: str | Path,
        *args: object,
        **kwargs: object,
    ) -> None:
        axis = figure.axes[0]
        legend = axis.get_legend()
        saved_figures[Path(filename).name] = {
            "dpi": kwargs.get("dpi"),
            "title": axis.get_title(),
            "xlabel": axis.get_xlabel(),
            "ylabel": axis.get_ylabel(),
            "legend": [text.get_text() for text in legend.get_texts()]
            if legend
            else [],
            "lines": len(axis.lines),
        }
        original_savefig(figure, filename, *args, **kwargs)

    monkeypatch.setattr(Figure, "savefig", savefig_spy)
    outputs = plot_evaluation_curves(
        "dev",
        scores_path=scores_path,
        figures_dir=figures_dir,
    )

    assert set(outputs) == {"roc", "det", "far_frr"}
    assert len(saved_figures) == 3
    assert all(path.is_file() for path in outputs.values())
    assert all(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n") for path in outputs.values())

    roc = saved_figures["roc_dev.png"]
    assert roc["dpi"] == 150
    assert roc["title"] == "Courbe ROC — dev"
    assert roc["xlabel"] == "Taux de fausses acceptations (FAR)"
    assert roc["ylabel"] == "Taux de vrais positifs (TVP)"
    assert roc["legend"] == [
        "Visage",
        "Empreinte",
        "Fusion (configuration provisoire)",
    ]
    assert roc["lines"] == 3

    det = saved_figures["det_dev.png"]
    assert det["dpi"] == 150
    assert det["title"] == "Courbe DET — dev"
    assert det["ylabel"] == "Taux de faux rejets (FRR)"
    assert det["lines"] == 3

    far_frr = saved_figures["far_frr_threshold_dev.png"]
    assert far_frr["dpi"] == 150
    assert far_frr["title"] == "FAR et FRR selon le seuil — dev"
    assert far_frr["xlabel"] == "Seuil de similarité"
    assert len(far_frr["legend"]) == 6
    assert far_frr["lines"] == 6


def test_plotting_rejects_split_with_wrong_scores_filename(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_test.csv", _score_rows())

    with pytest.raises(ValueError, match="scores_dev.csv"):
        plot_evaluation_curves(
            "dev",
            scores_path=scores_path,
            figures_dir=tmp_path / "figures",
        )


@pytest.mark.parametrize(
    ("rows", "error"),
    [
        ([], "genuines et imposteurs"),
        (
            [{"label": "impostor", "face_score": 0.2, "fp_score": 0.3}],
            "genuines et imposteurs",
        ),
        (
            [
                {"label": "genuine", "face_score": "nan", "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.3},
            ],
            "hors limites",
        ),
    ],
)
def test_plotting_rejects_empty_or_invalid_scores(
    tmp_path: Path,
    rows: list[dict[str, object]],
    error: str,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", rows)

    with pytest.raises(ValueError, match=error):
        plot_evaluation_curves(
            "dev",
            scores_path=scores_path,
            figures_dir=tmp_path / "figures",
        )

    assert not (tmp_path / "figures").exists()
