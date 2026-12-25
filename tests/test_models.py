"""Pengujian Lapisan 3 — kontrak dan kepatuhan komponen model.

Berkas ini adalah bukti utama klaim kebaruan penelitian: setiap komponen
model yang terdaftar wajib mematuhi kontrak yang sama. Pengujian dijalankan
untuk **seluruh** model yang terdaftar, sehingga algoritma baru yang
ditambahkan kelak otomatis ikut teruji.
"""

from __future__ import annotations

import pytest

from rra.contracts import ASPECTS, SENTIMENTS
from rra.models.base import AspectSentimentModel
from rra.models.registry import available_models, build_model, get_model_class
from rra.models.svm_model import SvmAspectSentimentModel

pytestmark = pytest.mark.kasus("U-03")

MODEL_NAMES = sorted(available_models())


def test_registry_is_not_empty() -> None:
    assert MODEL_NAMES, "Registri komponen model tidak boleh kosong."


def test_only_svm_registered() -> None:
    """Penelitian memakai satu komponen model: SVM linear."""
    assert set(available_models()) == {"svm"}


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_model_is_subclass_of_contract(name: str) -> None:
    assert issubclass(get_model_class(name), AspectSentimentModel)


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_model_fits_and_predicts(name: str, small_labels) -> None:
    texts, aspects, sentiments = small_labels
    model = get_model_class(name)()
    model.fit(texts, aspects, sentiments)
    predictions = model.predict(texts)

    assert len(predictions) == len(texts)
    for prediction in predictions:
        for item in prediction.items:
            assert item.aspect in ASPECTS
            assert item.sentiment in SENTIMENTS
            assert 0.0 <= item.confidence <= 1.0


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_predict_before_fit_is_refused(name: str) -> None:
    model = get_model_class(name)()
    with pytest.raises(RuntimeError):
        model.predict(["makanan hambar"])


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_fit_rejects_mismatched_lengths(name: str) -> None:
    model = get_model_class(name)()
    with pytest.raises(ValueError):
        model.fit(["a", "b"], [["makanan"]], [{"makanan": "positif"}])


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_predict_with_ids_assigns_identity(name: str, small_labels) -> None:
    texts, aspects, sentiments = small_labels
    model = get_model_class(name)()
    model.fit(texts, aspects, sentiments)
    predictions = model.predict_with_ids(texts, [f"R{i}" for i in range(len(texts))])
    assert [p.review_id for p in predictions] == [f"R{i}" for i in range(len(texts))]


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_predict_with_ids_rejects_mismatch(name: str, small_labels) -> None:
    texts, aspects, sentiments = small_labels
    model = get_model_class(name)()
    model.fit(texts, aspects, sentiments)
    with pytest.raises(ValueError):
        model.predict_with_ids(texts, ["R1"])


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_save_and_load_roundtrip(name: str, small_labels, tmp_path) -> None:
    texts, aspects, sentiments = small_labels
    model = get_model_class(name)()
    model.fit(texts, aspects, sentiments)

    target = tmp_path / f"{name}.joblib"
    model.save(target)
    assert target.exists()

    restored = get_model_class(name).load(target)
    original = [item.aspect for item in model.predict(texts)[0].items]
    reloaded = [item.aspect for item in restored.predict(texts)[0].items]
    assert original == reloaded


def test_build_model_follows_configuration(config) -> None:
    config._data["model"]["name"] = "svm"
    assert build_model(config).name == "svm"


def test_build_model_rejects_unknown_name(config) -> None:
    config._data["model"]["name"] = "tidak_ada"
    with pytest.raises(KeyError):
        build_model(config)


def test_every_model_declares_display_metadata() -> None:
    for name in MODEL_NAMES:
        cls = get_model_class(name)
        assert cls.display_name and cls.display_name != "Model Dasar"
        assert cls.description


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_sentiment_scores_cover_every_class(name: str, small_labels) -> None:
    """Regresi: skor sentimen harus tersedia untuk **setiap** kelas.

    Pernah terjadi kesalahan ketika kelas biner hanya menghasilkan satu
    nilai skor, sehingga ``argmax`` selalu menunjuk kelas pertama dan
    ketepatan sentimen anjlok. Pengujian ini memastikan jumlah skor
    sejalan dengan jumlah kelas pada setiap aspek.
    """
    import numpy as np

    from rra.models.sklearn_base import _class_scores

    texts, aspects, sentiments = small_labels
    model = get_model_class(name)()
    model.fit(texts, aspects, sentiments)
    matrix = model.vectorizer.transform(texts)

    for aspect, estimator in model.sentiment_models.items():
        scores = np.atleast_2d(_class_scores(estimator, matrix))
        assert scores.shape[1] == len(estimator.classes_), (
            f"Jumlah skor pada aspek '{aspect}' tidak sama dengan jumlah kelas."
        )
        assert np.allclose(scores.sum(axis=1), 1.0, atol=1e-6)


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_both_sentiment_classes_can_be_predicted(name: str) -> None:
    """Model harus mampu menghasilkan sentimen positif dan negatif."""
    texts = [
        "makanan hambar kuah tidak_enak bumbu tidak_meresap",
        "makanan enak lezat gurih porsi banyak bumbu meresap",
        "makanan hambar porsi sedikit",
        "makanan enak mantap porsi banyak",
    ]
    aspects = [["makanan"]] * 4
    sentiments = [
        {"makanan": "negatif"}, {"makanan": "positif"},
        {"makanan": "negatif"}, {"makanan": "positif"},
    ]
    model = get_model_class(name)()
    model.fit(texts, aspects, sentiments)
    predicted = {item.sentiment for p in model.predict(texts) for item in p.items}
    assert predicted == {"positif", "negatif"}


def test_svm_handles_aspect_present_in_every_example() -> None:
    """Aspek yang muncul di semua contoh tidak boleh membuat prediksi gagal.

    OneVsRestClassifier mengganti estimator aspek konstan dengan prediktor
    konstan yang punya ``predict_proba``, sehingga ``hasattr`` salah menyimpulkan
    bahwa seluruh estimator SVM menyediakannya.
    """
    texts = [
        "makanan enak pelayanan cepat", "makanan hambar pelayanan lambat",
        "makanan enak harga murah", "makanan dingin harga mahal",
        "makanan gurih pelayanan ramah", "makanan asin harga mahal",
    ]
    aspects = [["makanan", "pelayanan"], ["makanan", "pelayanan"], ["makanan", "harga"],
               ["makanan", "harga"], ["makanan", "pelayanan"], ["makanan", "harga"]]
    sentiments = [{"makanan": "positif", "pelayanan": "positif"},
                  {"makanan": "negatif", "pelayanan": "negatif"},
                  {"makanan": "positif", "harga": "positif"},
                  {"makanan": "negatif", "harga": "negatif"},
                  {"makanan": "positif", "pelayanan": "positif"},
                  {"makanan": "negatif", "harga": "negatif"}]
    model = get_model_class("svm")(tfidf={"min_df": 1})
    model.fit(texts, aspects, sentiments)
    predictions = model.predict(texts)
    assert len(predictions) == len(texts)
    assert all(any(i.aspect == "makanan" for i in p.items) for p in predictions)


def _data_klausa() -> tuple[list[str], list[list[str]], list[dict[str, str]], list[list[str]]]:
    baris = [
        (["makanannya enak"], {"makanan": "positif"}),
        (["makanannya hambar"], {"makanan": "negatif"}),
        (["parkirnya susah"], {"fasilitas": "negatif"}),
        (["parkirnya luas"], {"fasilitas": "positif"}),
        (["makanannya enak", "parkirnya susah"], {"makanan": "positif", "fasilitas": "negatif"}),
        (["makanannya hambar", "parkirnya luas"], {"makanan": "negatif", "fasilitas": "positif"}),
    ] * 3
    clauses = [list(k) for k, _ in baris]
    texts = [" ".join(k) for k in clauses]
    aspects = [list(sent) for _, sent in baris]
    sentiments = [dict(sent) for _, sent in baris]
    return texts, aspects, sentiments, clauses


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_sentimen_dibaca_per_klausa(name: str) -> None:
    texts, aspects, sentiments, clauses = _data_klausa()
    model = get_model_class(name)().fit(texts, aspects, sentiments, clauses=clauses)
    (prediksi,) = model.predict(["makanannya enak parkirnya susah"],
                                clauses=[["makanannya enak", "parkirnya susah"]])
    hasil = {item.aspect: item.sentiment for item in prediksi.items}
    assert hasil.get("makanan") == "positif"
    assert hasil.get("fasilitas") == "negatif"


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_model_tanpa_klausa_tetap_jalan(name: str, small_labels) -> None:
    texts, aspects, sentiments = small_labels
    model = get_model_class(name)().fit(texts, aspects, sentiments)
    AspectSentimentModel.validate(model.predict(texts))


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_proporsi_fallback_dilaporkan(name: str) -> None:
    texts, aspects, sentiments, clauses = _data_klausa()
    model = get_model_class(name)().fit(texts, aspects, sentiments, clauses=clauses)
    model.predict(["makanannya enak", "rasanya biasa"], clauses=[["makanannya enak"], ["rasanya biasa"]])
    proporsi = model.describe()["proporsi_fallback"]
    assert set(proporsi) <= set(ASPECTS)
    assert all(0.0 <= v <= 1.0 for v in proporsi.values())


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_artefak_versi_lama_ditolak_dengan_pesan(name: str, small_labels, tmp_path) -> None:
    import joblib

    texts, aspects, sentiments = small_labels
    path = get_model_class(name)().fit(texts, aspects, sentiments).save(tmp_path / "m.joblib")
    isi = joblib.load(path)
    isi["artifact_version"] = 1
    joblib.dump(isi, path)
    with pytest.raises(ValueError, match="Versi artefak"):
        get_model_class(name).load(path)


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# Subbab 2.6, 2.13, dan 3.1.3: ulasan tanpa aspek
# --------------------------------------------------------------------------- #
def _model() -> SvmAspectSentimentModel:
    teks = ["makanan enak", "pelayanan lambat", "makanan hambar", "pelayanan ramah",
            "harga mahal", "harga murah", "pertama kali bersama kantor"] * 6
    aspek = [["makanan"], ["pelayanan"], ["makanan"], ["pelayanan"], ["harga"], ["harga"], []] * 6
    nada = ["positif", "negatif", "negatif", "positif", "negatif", "positif", None] * 6
    sentimen = [{a[0]: s} if a else {} for a, s in zip(aspek, nada, strict=True)]
    return SvmAspectSentimentModel().fit(teks, aspek, sentimen)


@pytest.mark.kasus("U-03")
def test_ulasan_di_bawah_ambang_tidak_dipaksa_punya_aspek() -> None:
    kosong, isi = _model().predict(["pertama kali bersama kantor", "makanan hambar"])
    assert kosong.items == []
    assert "makanan" in kosong.aspects + isi.aspects
