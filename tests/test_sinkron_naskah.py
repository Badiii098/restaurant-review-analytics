"""Perilaku yang dijanjikan naskah proposal dan pernah berbeda di kode."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
import yaml
from fastapi.testclient import TestClient

from rra.api.app import create_app
from rra.contracts import AspectSentiment, Prediction, TrainingExample
from rra.models.svm_model import SvmAspectSentimentModel
from rra.pipeline import Pipeline
from rra.preprocess.cleaner import TextCleaner
from rra.preprocess.resources import aspek_klausa, teks_aspek

AKAR = Path(__file__).resolve().parents[1]
_bersih = TextCleaner()


# --------------------------------------------------------------------------- #
# Tabel L1.1 dan L1.3: kata penanda aspek
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("U-02")
@pytest.mark.parametrize(("teks", "aspek"), [
    # contoh penanda pada Tabel L1.1
    ("enak", "makanan"), ("hambar", "makanan"), ("porsi kecil", "makanan"),
    ("dingin", "makanan"), ("menu", "makanan"),
    ("ramah", "pelayanan"), ("lambat", "pelayanan"), ("lupa pesanan", "pelayanan"),
    ("cuek", "pelayanan"),
    ("mahal", "harga"), ("murah", "harga"), ("worth it", "harga"), ("biaya layanan", "harga"),
    ("nyaman", "suasana"), ("berisik", "suasana"), ("gerah", "suasana"), ("adem", "suasana"),
    ("parkir susah", "fasilitas"), ("toilet kotor", "fasilitas"), ("wifi lambat", "fasilitas"),
    # aturan keputusan pada Tabel L1.3
    ("mejanya kotor", "fasilitas"), ("sendoknya kotor", "fasilitas"),
    ("piringnya tidak bersih", "fasilitas"), ("tempat parkirnya sempit banget", "fasilitas"),
    ("nunggu lama", "pelayanan"), ("lama banget", "pelayanan"),
    ("antrean parkir panjang", "fasilitas"),
    ("ruangannya bau", "suasana"), ("ayamnya bau", "makanan"),
    ("AC dingin", "suasana"), ("ruangannya dingin", "suasana"), ("ayam bakarnya dingin", "makanan"),
    # negasi yang menempel pada kata penanda tetap dikenali
    ("kurang ramah", "pelayanan"), ("tidak nyaman", "suasana"),
])
def test_penanda_aspek_sesuai_panduan_anotasi(teks: str, aspek: str) -> None:
    assert aspek_klausa(_bersih.clean(teks)) == {aspek}


@pytest.mark.kasus("U-02")
def test_kata_datang_bukan_penanda_pelayanan() -> None:
    assert aspek_klausa(_bersih.clean("datang lagi bersama keluarga")) == set()


@pytest.mark.kasus("U-02")
def test_masukan_sentimen_memakai_penanda_yang_sama() -> None:
    klausa = _bersih.clean_clauses("mejanya kotor, suasananya nyaman")
    assert "meja" in teks_aspek(klausa, "fasilitas", "x")[0]
    assert "kotor" not in teks_aspek(klausa, "suasana", "x")[0]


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


@pytest.mark.kasus("I-02")
def test_label_tanpa_aspek_menggantikan_prediksi() -> None:
    prediksi = [Prediction("u1", [AspectSentiment("harga", "negatif", 0.6)])]
    hasil, diganti = Pipeline.label_menggantikan_prediksi(
        prediksi, [TrainingExample("u1", "teks", ())])
    assert (hasil[0].items, diganti) == ([], 1)


def _tulis_anotasi(akar: Path) -> Path:
    ref = akar / "data" / "reference"
    ref.mkdir(parents=True)
    (akar / "config").mkdir()
    (akar / "config" / "default.yaml").write_text(
        (AKAR / "config" / "default.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    pd.DataFrame([
        {"review_id": "u1", "text": "makanan enak", "aspect": "makanan", "sentiment": "positif"},
        {"review_id": "u2", "text": "pertama kali ke sini", "aspect": "", "sentiment": ""},
    ]).to_csv(ref / "anotator_1.csv", index=False)
    return ref / "labels.csv"


def _gabung(akar: Path, *opsi: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(AKAR / "scripts" / "merge_labels.py"),
                           "--root", str(akar), *opsi], capture_output=True, text=True,
                          encoding="utf-8", check=False)


@pytest.mark.kasus("U-10")
def test_merge_labels_lengkap_menyimpan_ulasan_tanpa_aspek(tmp_path: Path) -> None:
    from rra.io_layer.loader import load_training_examples

    label = _tulis_anotasi(tmp_path)
    assert _gabung(tmp_path, "--lengkap").returncode == 0
    contoh = {e.review_id: e for e in load_training_examples(label)}
    assert contoh["u2"].aspects == () and contoh["u2"].sentiments == {}
    assert contoh["u1"].aspects == ("makanan",)


@pytest.mark.kasus("U-10")
def test_merge_labels_belum_lengkap_tidak_menganggap_baris_kosong_tanpa_aspek(tmp_path: Path) -> None:
    label = _tulis_anotasi(tmp_path)
    proses = _gabung(tmp_path)
    assert proses.returncode == 0 and "--lengkap" in proses.stdout
    assert set(pd.read_csv(label)["review_id"]) == {"u1"}


# --------------------------------------------------------------------------- #
# Tabel 3.4: bukti N-01 dan N-04 dapat dibaca aplikasi
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("U-13")
def test_bukti_manual_berformat_json() -> None:
    katalog = yaml.safe_load((AKAR / "config" / "kebutuhan.yaml").read_text(encoding="utf-8"))
    bukti = [k["bukti"] for k in katalog["kasus"] if k.get("bukti")]
    assert bukti and all(b.endswith(".json") for b in bukti)


@pytest.fixture
def proyek(tmp_path: Path):
    """Proyek kecil berisi data contoh dan hasil analisis yang tersimpan."""
    import shutil

    from rra.config import Config
    from rra.io_layer.sample_data import generate_dataset, write_dataset
    from rra.services import tahap

    shutil.copytree(AKAR / "config", tmp_path / "config")
    write_dataset(generate_dataset(n_reviews=240, seed=7), tmp_path)
    cfg = Config.load(root=tmp_path)
    tahap.analisis(cfg)
    return cfg


@pytest.mark.kasus("S-02")
def test_halaman_kebutuhan_terbuka_setelah_uji_mutasi(proyek) -> None:
    laporan = proyek.path("paths.reports")
    laporan.mkdir(exist_ok=True)
    (laporan / "mutation.txt").write_text("Skor mutasi: 60.38% (ambang 70.0%)\n", encoding="utf-8")
    (laporan / "mutation.json").write_text(json.dumps({"skor": 60.38, "hasil": "gagal"}), encoding="utf-8")
    respons = TestClient(create_app(proyek), raise_server_exceptions=False).get("/api/v1/kebutuhan")
    assert respons.status_code == 200
    assert {k["kode"]: k["hasil"] for k in respons.json()["kasus"]}["N-04"] == "gagal"


@pytest.mark.kasus("S-01")
def test_skrip_benchmark_sama_format_dengan_cli(proyek) -> None:
    akar = proyek.root
    proses = subprocess.run([sys.executable, str(AKAR / "scripts" / "benchmark.py"), "--root",
                             str(akar), "--repeat", "2"], capture_output=True, text=True,
                            encoding="utf-8", check=False)
    assert proses.returncode == 0, proses.stderr
    isi = json.loads((akar / "reports" / "benchmark.json").read_text(encoding="utf-8"))
    assert isi["summary"]["n_pengulangan"] == 2 and len(isi["perulangan"]) == 2


# --------------------------------------------------------------------------- #
# Subbab 3.1.5 dan Gambar 3.8: frasa dan rekomendasi per restoran
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("S-02")
def test_frasa_dan_rekomendasi_per_restoran(proyek) -> None:
    klien = TestClient(create_app(proyek))
    restoran = klien.get("/api/v1/prioritas/restoran").json()["restoran"]
    assert any(r["frasa"] for r in restoran)
    ulasan = pd.read_csv(proyek.path("paths.reviews_file"), dtype=str).set_index("review_id")["restaurant"]
    for r in restoran:
        assert {(f["aspect"], f["phrase"]) for f in r["frasa"]} == \
               {(k["aspect"], k["phrase"]) for k in r["rekomendasi"]}
        for f in r["frasa"]:
            assert f["frequency"] >= 3
            assert all(ulasan[i] == r["nama"] for i in f["example_review_ids"])
    gabungan = klien.get("/api/v1/hasil/terakhir").json()["frasa"]
    assert len({(f["aspect"], f["rank"]) for f in gabungan}) == len(gabungan)


@pytest.mark.kasus("S-02")
def test_basis_data_lama_dipindahkan_tanpa_kehilangan_frasa(tmp_path: Path) -> None:
    from rra.storage.repository import ResultRepository

    berkas = tmp_path / "lama.sqlite"
    with sqlite3.connect(berkas) as kon:
        kon.executescript("""
            CREATE TABLE runs (run_id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
              model_name TEXT NOT NULL, n_reviews INTEGER NOT NULL, weights_json TEXT NOT NULL,
              timings_json TEXT NOT NULL, config_json TEXT NOT NULL);
            CREATE TABLE priorities (run_id INTEGER NOT NULL, restaurant TEXT NOT NULL DEFAULT '',
              n_reviews INTEGER NOT NULL DEFAULT 0, rank INTEGER NOT NULL, aspect TEXT NOT NULL,
              label TEXT NOT NULL, priority REAL NOT NULL, volume REAL NOT NULL, severity REAL NOT NULL,
              diversity REAL NOT NULL, n_negative INTEGER NOT NULL, n_total INTEGER NOT NULL,
              n_phrases INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (run_id, restaurant, aspect));
            CREATE TABLE phrases (run_id INTEGER NOT NULL, aspect TEXT NOT NULL, rank INTEGER NOT NULL,
              phrase TEXT NOT NULL, frequency INTEGER NOT NULL, tfidf_weight REAL NOT NULL,
              score REAL NOT NULL, example_review_ids TEXT NOT NULL, PRIMARY KEY (run_id, aspect, rank));
            CREATE TABLE recommendations (run_id INTEGER NOT NULL, aspect TEXT NOT NULL,
              phrase TEXT NOT NULL, action TEXT NOT NULL, evidence TEXT NOT NULL);
            INSERT INTO runs VALUES (1, 'w', 'svm', 1, '{}', '{}', '{}');
            INSERT INTO phrases VALUES (1, 'harga', 1, 'mahal', 3, 1.0, 1.0, '[]');
            INSERT INTO recommendations VALUES (1, 'harga', 'mahal', 'Tinjau harga', '[]');
        """)
    gudang = ResultRepository(berkas)
    gudang.initialize()
    assert [f["phrase"] for f in gudang.load_phrases(1)] == ["mahal"]
    assert [r["action"] for r in gudang.load_recommendations(1)] == ["Tinjau harga"]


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


# --------------------------------------------------------------------------- #
# Subbab 2.8 dan 3.1.5: uji otomatis; Tabel 3.6: versi pustaka
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("U-13")
def test_ci_berjalan_pada_setiap_push() -> None:
    alur = yaml.safe_load((AKAR / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    pemicu = alur.get("on", alur.get(True))
    assert "push" in pemicu and not (pemicu["push"] or {}).get("branches")


@pytest.mark.kasus("U-13")
def test_versi_pyproject_sama_dengan_requirements() -> None:
    import re
    import tomllib

    def versi(baris: list[str]) -> dict[str, str]:
        cocok = (re.match(r"([A-Za-z0-9_.-]+)\s*>=\s*([\d.]+)", b.strip()) for b in baris)
        return {m.group(1).lower(): m.group(2) for m in cocok if m}

    minta = versi((AKAR / "requirements.txt").read_text(encoding="utf-8").splitlines())
    proyek_ = tomllib.loads((AKAR / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    paket = versi([*proyek_["dependencies"], *proyek_["optional-dependencies"]["dev"]])
    assert {k: v for k, v in paket.items() if k in minta} == {k: minta[k] for k in paket if k in minta}


# --------------------------------------------------------------------------- #
# Subbab 2.7: aturan rekomendasi mengikuti frasa pemicunya
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("U-06")
@pytest.mark.parametrize(("aspek", "frasa", "kata"), [
    ("fasilitas", "tempat duduknya sempit", "tempat duduk"),
    ("fasilitas", "parkir sempit", "parkir"),
    ("fasilitas", "toilet kotor", "toilet"),
    ("fasilitas", "meja kotor", "meja"),
    ("fasilitas", "sempit", "tempat duduk"),
    ("makanan", "tidak enak", "bumbu"),
])
def test_tindakan_sesuai_frasa_pemicu(aspek: str, frasa: str, kata: str) -> None:
    from rra.decision.rules import recommend_action

    assert kata in recommend_action(aspek, frasa)
