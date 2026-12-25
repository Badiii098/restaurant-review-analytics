"""Pengujian integrasi alur end-to-end dan lapisan penyimpanan/laporan."""

from __future__ import annotations

from pathlib import Path

import pytest

from rra.contracts import ASPECTS, RawReview
from rra.pipeline import Pipeline, PipelineError
from rra.report.report import ReportWriter, coverage_frame
from rra.storage.repository import ResultRepository

pytestmark = pytest.mark.kasus("I-02")

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def output(dataset_root):
    from rra.config import Config

    cfg = Config.load(root=dataset_root)
    return cfg, Pipeline(cfg).run()


def test_pipeline_completes_all_stages(output) -> None:
    _, result = output
    assert set(result.timings) == {
        "01_muat_data", "02_praproses", "03_muat_label",
        "04_latih_model", "05_klasifikasi", "06_modul_keputusan", "total",
    }
    assert result.n_reviews > 0
    assert result.decision is not None


def test_every_review_gets_a_prediction(output) -> None:
    _, result = output
    assert len(result.predictions) == result.n_reviews
    assert all(prediction.items for prediction in result.predictions)


def test_decision_output_is_complete(output) -> None:
    _, result = output
    decision = result.decision
    assert len(decision.priorities) == len(ASPECTS)
    assert decision.weights
    assert decision.recommendations
    assert decision.audit_lines()
    assert all("Volume" in line for line in decision.audit_lines())


def test_priorities_are_ranked_from_one(output) -> None:
    _, result = output
    ranks = [item.rank for item in result.decision.priorities]
    assert ranks == list(range(1, len(ranks) + 1))


def test_data_quality_summary_is_produced(output) -> None:
    _, result = output
    assert result.data_quality["total"] == result.n_reviews
    assert "panjang_rata_rata" in result.data_quality


def test_frames_are_non_empty(output) -> None:
    cfg, result = output
    pipeline = Pipeline(cfg)
    assert not pipeline.priorities_frame(result).empty
    assert not pipeline.phrases_frame(result).empty
    assert not pipeline.predictions_frame(result).empty


def test_coverage_frame_covers_every_aspect(output) -> None:
    _, result = output
    reviews = [RawReview(review_id="R1", text="a")]
    frame = coverage_frame(reviews, result.decision)
    assert set(frame["kode_aspek"]) == set(ASPECTS)


def test_storage_roundtrip(output, tmp_path) -> None:
    cfg, result = output
    from rra.decision.severity import severity_map

    reviews = Pipeline(cfg).load_reviews()
    repository = ResultRepository(tmp_path / "hasil.sqlite")
    run_id = repository.save_run(
        model_name=result.model_name,
        decision=result.decision,
        severities=severity_map(reviews),
        reviews=reviews,
        timings=result.timings,
    )
    repository.save_predictions(run_id, result.predictions)

    assert repository.latest_run_id() == run_id
    priorities = repository.load_priorities()
    assert len(priorities) == len(ASPECTS)
    assert priorities[0]["rank"] == 1
    assert repository.load_phrases()
    assert repository.load_recommendations()


def test_second_run_gets_a_new_id(output, tmp_path) -> None:
    cfg, result = output
    from rra.decision.severity import severity_map

    reviews = Pipeline(cfg).load_reviews()
    repository = ResultRepository(tmp_path / "dua.sqlite")
    first = repository.save_run(model_name="svm", decision=result.decision,
                               severities=severity_map(reviews), reviews=reviews)
    second = repository.save_run(model_name="svm", decision=result.decision,
                                severities=severity_map(reviews), reviews=reviews)
    assert second > first


def test_report_writer_produces_all_files(output, tmp_path) -> None:
    cfg, result = output
    writer = ReportWriter(tmp_path / "laporan")
    reviews = Pipeline(cfg).load_reviews()
    written = writer.write_all(
        output=result,
        extra_frames={"cakupan": coverage_frame(reviews, result.decision)},
        summary={"model": result.model_name},
        tag="uji",
    )
    for path in written.values():
        assert path.exists() and path.stat().st_size > 0
    markdown = written["report_md"].read_text(encoding="utf-8")
    assert "Peringkat prioritas" in markdown
    assert "Frasa keluhan dominan" in markdown
    assert "Rekomendasi tindakan" in markdown


def test_pipeline_reports_missing_data_clearly(tmp_path) -> None:
    from rra.config import Config

    cfg = Config.load(root=ROOT)
    cfg.root = tmp_path
    with pytest.raises(PipelineError):
        Pipeline(cfg).load_reviews()


def test_pipeline_reports_missing_labels_clearly(tmp_path) -> None:
    """Data ulasan ada, label tidak — pesan galat harus menuntun pengguna."""
    from conftest import make_project

    from rra.config import Config

    root = make_project(tmp_path / "proyek", n_reviews=40, seed=3)
    labels = root / "data" / "reference" / "labels.csv"
    labels.unlink()

    cfg = Config.load(root=root)
    with pytest.raises(PipelineError) as info:
        Pipeline(cfg).load_labels()
    assert "anotasi" in str(info.value).lower() or "label" in str(info.value).lower()


def test_klasifikasi_membaca_klausa_aspek(output) -> None:
    _, result = output
    proporsi = result.model_info["proporsi_fallback"]
    assert proporsi
    assert min(proporsi.values()) < 1.0


def test_training_arrays_menyertakan_klausa() -> None:
    from rra.contracts import TrainingExample

    contoh = [TrainingExample(review_id="a", text="x", aspects=("makanan",),
                              sentiments={"makanan": "positif"}),
              TrainingExample(review_id="b", text="y", aspects=("harga",),
                              sentiments={"harga": "negatif"})]
    texts, aspects, sentiments, clauses = Pipeline.training_arrays(
        contoh, {"a": "makanan enak", "b": "harga mahal"},
        {"a": ("makanan enak",), "b": ("harga mahal",)})
    assert texts == ["makanan enak", "harga mahal"]
    assert clauses == [["makanan enak"], ["harga mahal"]]


def test_ulasan_berlabel_memakai_label_anotasi(output) -> None:
    cfg, result = output
    label = {c.review_id: c for c in Pipeline(cfg).load_labels() if c.aspects}
    prediksi = {p.review_id: p for p in result.predictions}
    dicek = 0
    for rid, contoh in label.items():
        if rid not in prediksi:
            continue
        pasangan = {(i.aspect, i.sentiment) for i in prediksi[rid].items}
        assert pasangan == {(a, contoh.sentiments.get(a, "netral")) for a in contoh.aspects}, rid
        dicek += 1
    assert dicek > 0
    assert result.n_label_dipakai == dicek


# --- Angka data Bab IV yang dijanjikan proposal (subbab 1.1, 2.7, 3.1.3) ---------------
import json as _json  # noqa: E402

import pandas as _pd  # noqa: E402

from rra.analysis import temuan  # noqa: E402
from rra.contracts import AspectSentiment as _AS  # noqa: E402
from rra.contracts import Prediction as _Pred  # noqa: E402
from rra.contracts import AspectSentiment, Prediction, TrainingExample


def test_korelasi_volume_keragaman_gabungan_dan_per_restoran() -> None:
    baris = [{"restaurant": r, "n_negative": n, "n_phrases": n * 2}
             for r in ("A", "B") for n in (1, 2, 3, 4, 5)]
    hasil = temuan.korelasi_volume_keragaman(baris)
    assert hasil["n_pasangan"] == 10
    assert hasil["gabungan"] == 1.0 and hasil["per_restoran"] == {"A": 1.0, "B": 1.0}
    # nilai konstan: korelasi tidak terdefinisi, bukan galat
    assert temuan.korelasi_volume_keragaman(
        [{"restaurant": "A", "n_negative": 1, "n_phrases": 0}] * 5)["gabungan"] is None


def test_ulasan_tanpa_aspek_dicatat() -> None:
    prediksi = [_Pred("a", [_AS("makanan", "positif", 0.9)]), _Pred("b", [])]
    assert temuan.tanpa_aspek_klasifikasi(prediksi) == {"n_ulasan": 2, "tanpa_aspek": 1, "proporsi": 0.5}
    anotasi = _pd.DataFrame({"review_id": ["a", "a", "b", "c"],
                            "aspect": ["makanan", "harga", "", ""]})
    assert temuan.tanpa_aspek_anotasi(anotasi)["tanpa_aspek"] == 2


def test_keluhan_pada_ulasan_bintang_3_5() -> None:
    label = _pd.DataFrame({"review_id": ["a", "a", "b", "c"],
                          "aspect": ["makanan", "fasilitas", "makanan", "pelayanan"],
                          "sentiment": ["positif", "negatif", "positif", "negatif"]})
    ulasan = _pd.DataFrame({"review_id": ["a", "b", "c"], "rating": [5, 4, 1]})
    hasil = temuan.keluhan_bintang_3_5(label, ulasan)
    assert hasil["ulasan_berlabel_bintang_3_5"] == 2 and hasil["yang_memuat_keluhan"] == 1
    assert hasil["per_aspek"]["fasilitas"] == {"label_negatif": 1, "dari_bintang_3_5": 1, "proporsi": 1.0}
    assert hasil["per_aspek"]["pelayanan"]["dari_bintang_3_5"] == 0


def test_analisis_menulis_temuan_bab4(tmp_path: Path) -> None:
    from conftest import make_project

    from rra.config import Config
    from rra.services import tahap

    root = make_project(tmp_path, n_reviews=120)
    tahap.analisis(Config.load(root=root))
    isi = _json.loads((root / "reports" / "temuan_bab4.json").read_text(encoding="utf-8"))
    assert set(isi) == {"korelasi_volume_keragaman", "tanpa_aspek_klasifikasi",
                        "tanpa_aspek_anotasi", "keluhan_bintang_3_5",
                        "jumlah_fitur_tfidf", "proporsi_tanpa_klausa_penanda", "leksikon"}
    assert isi["jumlah_fitur_tfidf"] > 0
    assert 0.0 <= isi["leksikon"]["negatif_tertangkap"] <= 1.0
    assert isi["tanpa_aspek_klasifikasi"]["n_ulasan"] == 120
    assert isi["keluhan_bintang_3_5"] is not None


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("I-02")
def test_label_tanpa_aspek_menggantikan_prediksi() -> None:
    prediksi = [Prediction("u1", [AspectSentiment("harga", "negatif", 0.6)])]
    hasil, diganti = Pipeline.label_menggantikan_prediksi(
        prediksi, [TrainingExample("u1", "teks", ())])
    assert (hasil[0].items, diganti) == ([], 1)
