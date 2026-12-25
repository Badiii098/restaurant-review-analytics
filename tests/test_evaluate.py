"""Pengujian modul evaluasi — sumber angka pada Bab IV."""

from __future__ import annotations

import pytest

from rra.contracts import AspectSentiment, Prediction
from rra.evaluate import (
    cross_validate,
    evaluate_phrase_quality,
    multilabel_metrics,
    precision_at_k,
    sentiment_metrics,
)
from rra.models.registry import get_model_class
from rra.models.svm_model import SvmAspectSentimentModel

pytestmark = pytest.mark.kasus("I-01")


def test_multilabel_metrics_perfect_prediction() -> None:
    truth = [["makanan"], ["harga"], ["makanan", "harga"]]
    scores = multilabel_metrics(truth, truth)
    assert scores["micro_f1"] == 1.0
    assert scores["macro_f1_aktif"] == 1.0
    assert scores["hamming_loss"] == 0.0
    assert scores["subset_accuracy"] == 1.0


def test_macro_f1_counts_absent_aspects_as_zero() -> None:
    """Angka utama sengaja ketat: aspek yang tak pernah dikenali tetap nol."""
    truth = [["makanan"], ["makanan"]]
    scores = multilabel_metrics(truth, truth)
    assert scores["macro_f1"] < 1.0
    assert scores["macro_f1_aktif"] == 1.0
    assert scores["aspek_dinilai"] == ["makanan"]


def test_multilabel_metrics_reports_every_aspect() -> None:
    scores = multilabel_metrics([["makanan"]], [["makanan"]])
    assert set(scores["per_aspect"]) == {"makanan", "pelayanan", "harga", "suasana", "fasilitas"}


def test_multilabel_metrics_detects_missing_label() -> None:
    scores = multilabel_metrics([["makanan", "harga"]], [["makanan"]])
    assert scores["macro_recall"] < 1.0
    assert scores["per_aspect"]["harga"]["recall"] == 0.0


def test_sentiment_metrics_only_compares_shared_aspects() -> None:
    truth = [{"makanan": "negatif"}]
    predictions = [Prediction("R1", [AspectSentiment("makanan", "negatif", 0.9)])]
    scores = sentiment_metrics(truth, predictions)
    assert scores["accuracy"] == 1.0
    assert scores["n_pasangan"] == 1


def test_sentiment_metrics_ignores_unpredicted_aspect() -> None:
    truth = [{"makanan": "negatif", "harga": "positif"}]
    predictions = [Prediction("R1", [AspectSentiment("makanan", "negatif", 0.9)])]
    scores = sentiment_metrics(truth, predictions)
    assert scores["n_pasangan"] == 1


def test_sentiment_metrics_handles_empty_input() -> None:
    scores = sentiment_metrics([], [])
    assert scores["accuracy"] == 0.0 and scores["n_pasangan"] == 0


def test_cross_validate_reports_every_fold(small_labels) -> None:
    texts, aspects, sentiments = small_labels
    report = cross_validate(lambda: get_model_class("svm")(), texts, aspects, sentiments, folds=4)
    assert report["folds"] == 4
    assert len(report["per_fold"]) == 4
    assert len(report["macro_f1_aspect"]) == 4
    assert 0.0 <= report["summary"]["aspect_macro_f1_mean"] <= 1.0


def test_cross_validate_is_reproducible(small_labels) -> None:
    texts, aspects, sentiments = small_labels
    first = cross_validate(lambda: get_model_class("svm")(), texts, aspects, sentiments,
                            folds=4, seed=11)
    second = cross_validate(lambda: get_model_class("svm")(), texts, aspects, sentiments,
                             folds=4, seed=11)
    assert first["macro_f1_aspect"] == second["macro_f1_aspect"]


def test_precision_at_k_counts_exact_match() -> None:
    result = precision_at_k(["pelayanan lambat", "harga mahal"], ["pelayanan lambat"], k=5)
    assert result["hits"] == 1
    assert result["precision"] == 0.5


def test_precision_at_k_allows_subphrase_match() -> None:
    result = precision_at_k(["pelayanan lambat sekali"], ["pelayanan lambat"], k=5)
    assert result["hits"] == 1


def test_precision_at_k_respects_k_limit() -> None:
    result = precision_at_k(["a", "b", "c"], ["c"], k=2)
    assert result["hits"] == 0
    assert result["precision"] == 0.0


def test_precision_at_k_handles_empty_input() -> None:
    assert precision_at_k([], ["apa saja"])["precision"] == 0.0


def test_evaluate_phrase_quality_averages_aspects() -> None:
    class Item:
        def __init__(self, phrase: str) -> None:
            self.phrase = phrase

    phrases = {"makanan": [Item("makanan hambar")], "harga": [Item("harga mahal")]}
    gold = {"makanan": ["hambar"], "harga": ["tidak ada"]}
    result = evaluate_phrase_quality(phrases, gold, k=5)
    assert result["mean_precision"] == 0.5


def test_cross_validate_menerima_klausa(small_labels) -> None:
    texts, aspects, sentiments = small_labels
    clauses = [[t] for t in texts]
    report = cross_validate(lambda: get_model_class("svm")(), texts, aspects, sentiments,
                            folds=4, clauses=clauses)
    assert len(report["per_fold"]) == 4


def _tiga_restoran(small_labels):
    texts, aspects, sentiments = small_labels
    return texts * 3, aspects * 3, sentiments * 3, ["a"] * 8 + ["b"] * 8 + ["c"] * 8


def test_lipatan_berstrata_restoran(small_labels) -> None:
    texts, aspects, sentiments, groups = _tiga_restoran(small_labels)
    report = cross_validate(lambda: get_model_class("svm")(), texts, aspects, sentiments,
                            folds=4, groups=groups)
    for lipatan in report["per_fold"]:
        assert set(lipatan["sebaran_restoran"]) == {"a", "b", "c"}
        assert sum(lipatan["sebaran_kelas"].values()) >= lipatan["n_test"]


def test_default_lima_lipatan(small_labels, config) -> None:
    texts, aspects, sentiments, _ = _tiga_restoran(small_labels)
    report = cross_validate(lambda: get_model_class("svm")(), texts, aspects, sentiments)
    assert report["folds"] == 5
    assert int(config.get("evaluation.folds")) == 5
    assert int(config.get("model.cv_folds")) == 5


def test_ulasan_campuran_dibandingkan_klausa_vs_seluruh_ulasan() -> None:
    """Proposal 3.1.5: Macro-F1 sentimen ulasan campuran, masukan klausa vs seluruh ulasan."""
    from rra.evaluate import ulasan_campuran

    assert ulasan_campuran({"makanan": "positif", "fasilitas": "negatif"})
    assert not ulasan_campuran({"makanan": "positif", "harga": "positif"})
    assert not ulasan_campuran({"makanan": "negatif"})

    pola = [
        (["makanan enak", "parkir susah"], ["makanan", "fasilitas"], {"makanan": "positif", "fasilitas": "negatif"}),
        (["makanan hambar", "parkir luas"], ["makanan", "fasilitas"], {"makanan": "negatif", "fasilitas": "positif"}),
        (["makanan enak"], ["makanan"], {"makanan": "positif"}),
        (["makanan hambar"], ["makanan"], {"makanan": "negatif"}),
        (["parkir susah"], ["fasilitas"], {"fasilitas": "negatif"}),
        (["parkir luas"], ["fasilitas"], {"fasilitas": "positif"}),
    ]
    data = pola * 6
    klausa = [k for k, _, _ in data]
    texts = [" ".join(k) for k in klausa]
    aspects = [a for _, a, _ in data]
    sentiments = [s for _, _, s in data]
    report = cross_validate(lambda: get_model_class("svm")(), texts, aspects, sentiments,
                            folds=3, seed=7, clauses=klausa)
    campuran = report["summary"]["ulasan_campuran"]
    assert campuran["n_ulasan"] == 12
    assert campuran["macro_f1_masukan_klausa"] is not None
    assert campuran["macro_f1_masukan_seluruh_ulasan"] is not None
    # Masukan per klausa memisahkan "makanan enak" dari "parkir susah".
    assert campuran["macro_f1_masukan_klausa"] >= campuran["macro_f1_masukan_seluruh_ulasan"]


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# Subbab 2.6, 2.13, dan 3.1.4: isi laporan evaluasi
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("I-01")
def test_laporan_evaluasi_memuat_rincian_sentimen() -> None:
    from rra.evaluate import cross_validate

    teks = ["makanan enak", "makanan hambar", "harga mahal", "harga murah", "harga biasa"] * 8
    aspek = [["makanan"], ["makanan"], ["harga"], ["harga"], ["harga"]] * 8
    nada = ["positif", "negatif", "negatif", "positif", "netral"] * 8
    sentimen = [{a[0]: s} for a, s in zip(aspek, nada, strict=True)]
    hasil = cross_validate(SvmAspectSentimentModel, teks, aspek, sentimen, folds=4,
                           clauses=[[t] for t in teks])
    lipatan = hasil["per_fold"][0]
    assert sum(sum(v.values()) for v in lipatan["sebaran_sentimen"].values()) == lipatan["n_test"]
    per_kelas = hasil["summary"]["sentimen_per_kelas"]
    assert set(per_kelas) == {"positif", "negatif", "netral"}
    assert {"precision", "recall", "f1", "support"} <= set(per_kelas["netral"])
    assert set(hasil["summary"]["sentimen_per_aspek_kelas"]["harga"]) == {"positif", "negatif", "netral"}
    pasangan = hasil["summary"]["pasangan_sentimen"]
    assert pasangan["acuan"] == 40 and pasangan["dinilai"] <= 40
    assert 0.0 <= hasil["summary"]["proporsi_tanpa_klausa_penanda"]["makanan"] <= 1.0
