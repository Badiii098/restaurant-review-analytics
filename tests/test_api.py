"""Uji sistem lapis 5a: API FastAPI menyajikan bukti tiap tahap penelitian."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rra.api.app import create_app
from rra.config import Config
from rra.services import tahap
from rra.storage.repository import ResultRepository

from conftest import make_project
import contextlib
import json
import sqlite3
import pandas as pd

pytestmark = pytest.mark.kasus("S-02")

ENDPOINT = ["status", "data", "anotasi", "kebutuhan", "desain", "iterasi", "hasil/terakhir",
            "sensitivitas", "pengujian", "pakar", "hipotesis", "prioritas/restoran"]


@pytest.fixture(scope="module")
def proyek(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = make_project(tmp_path_factory.mktemp("api"), n_reviews=200)
    tahap.analisis(Config.load(root=root))
    return root


@pytest.fixture()
def klien(proyek: Path) -> TestClient:
    return TestClient(create_app(Config.load(root=proyek), dist_dir=proyek / "tidak-ada"))


@pytest.mark.parametrize("nama", ENDPOINT)
def test_setiap_endpoint_menjawab(klien: TestClient, nama: str) -> None:
    respons = klien.get(f"/api/v1/{nama}")
    assert respons.status_code == 200, respons.text
    assert isinstance(respons.json(), dict)


def test_api_tanpa_hasil(tmp_path: Path) -> None:
    root = make_project(tmp_path, n_reviews=60)
    klien = TestClient(create_app(Config.load(root=root), dist_dir=tmp_path / "x"))
    for nama in ENDPOINT:
        assert klien.get(f"/api/v1/{nama}").status_code == 200, nama
    hasil = klien.get("/api/v1/hasil/terakhir").json()
    assert hasil["status"] == "belum_tersedia"
    assert "rra.cli run" in hasil["langkah"]


def test_hasil_sama_dengan_repository(klien: TestClient, proyek: Path) -> None:
    gudang = ResultRepository(Config.load(root=proyek).path("paths.db_path"))
    hasil = klien.get("/api/v1/hasil/terakhir").json()
    assert hasil["status"] == "selesai"
    harapan = [(r["aspect"], round(r["priority"], 6)) for r in gudang.load_priorities()]
    assert [(r["aspect"], round(r["priority"], 6)) for r in hasil["prioritas"]] == harapan
    assert len(hasil["prioritas"]) == 5
    assert hasil["run"]["n_reviews"] == 200


def test_hasil_nomor_tidak_ada_404(klien: TestClient) -> None:
    assert klien.get("/api/v1/hasil/9999").status_code == 404


def test_analisis_bersamaan_409(proyek: Path) -> None:
    app = create_app(Config.load(root=proyek), dist_dir=proyek / "x")
    kunci: threading.Lock = app.state.kunci_analisis
    kunci.acquire()
    try:
        respons = TestClient(app).post("/api/v1/analisis")
    finally:
        kunci.release()
    assert respons.status_code == 409
    assert respons.json()["detail"] == "Analisis sedang berjalan"


def test_root_tanpa_build(klien: TestClient) -> None:
    respons = klien.get("/")
    assert respons.status_code == 200
    assert "npm --prefix frontend run build" in respons.text


def test_root_menyajikan_spa(proyek: Path, tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>RRA</html>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    klien = TestClient(create_app(Config.load(root=proyek), dist_dir=tmp_path))
    assert klien.get("/").text == "<html>RRA</html>"
    assert klien.get("/hasil").text == "<html>RRA</html>"
    assert klien.get("/assets/app.js").text == "console.log(1)"
    assert klien.get("/api/v1/tidak-ada").status_code == 404


def test_openapi_memuat_skema_kontrak(klien: TestClient) -> None:
    skema = klien.get("/api/v1/openapi.json").json()["components"]["schemas"]
    assert "AspectPriority" in skema


def test_hipotesis_tiga_rm(klien: TestClient) -> None:
    isi = klien.get("/api/v1/hipotesis").json()
    assert [h["rm"] for h in isi["hipotesis"]] == [1, 2, 3, 3]
    assert [h.get("jenis") for h in isi["hipotesis"][2:]] == ["utama", "pembanding"]


def test_data_menandai_sampel_belum_ditetapkan(klien: TestClient) -> None:
    isi = klien.get("/api/v1/data").json()
    assert isi["sampling"]["n"] == 8
    assert isi["sampling"]["ditetapkan"] is False
    assert isi["ulasan"]["total"] == 200


def test_kebutuhan_terlacak_penuh(klien: TestClient) -> None:
    isi = klien.get("/api/v1/kebutuhan").json()
    assert isi["persen_terlacak"] == 100.0
    assert len(isi["kebutuhan"]) == 12  # FR-01..08 + KNF-01..04 (Tabel 3.2)


def test_perintah_serve_terdaftar() -> None:
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    hasil = subprocess.run([sys.executable, "-m", "rra.cli", "serve", "--help"],
                           capture_output=True, text=True, encoding="utf-8", env={"PYTHONPATH": str(root / "src"),
                                                                "PATH": ""}, timeout=120)
    assert hasil.returncode == 0, hasil.stderr
    assert "--port" in hasil.stdout


def test_ekspor_openapi(tmp_path: Path) -> None:
    import importlib.util
    import json

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("export_contracts", root / "scripts" / "export_contracts.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    target = modul.tulis_openapi(tmp_path / "openapi.json")
    assert "AspectPriority" in json.loads(target.read_text(encoding="utf-8"))["components"]["schemas"]


def test_endpoint_tahap_tanpa_parameter(klien: TestClient) -> None:
    jalur = klien.get("/api/v1/openapi.json").json()["paths"]
    for nama in ("status", "data", "hipotesis"):
        assert not jalur[f"/api/v1/{nama}"]["get"].get("parameters"), nama


def test_langkah_api_portabel(klien: TestClient) -> None:
    import json as _json

    teks = _json.dumps([klien.get(f"/api/v1/{n}").json() for n in ENDPOINT])
    assert "PYTHONPATH=" not in teks


# --- Peringkat aspek per restoran (iterasi 1) -------------------------------------


@pytest.fixture(scope="module")
def proyek_restoran(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = make_project(tmp_path_factory.mktemp("api-restoran"), n_reviews=200)
    tahap.analisis(Config.load(root=root))
    return root


def test_prioritas_restoran_sama_dengan_repository(proyek_restoran: Path) -> None:
    import pandas as pd

    klien = TestClient(create_app(Config.load(root=proyek_restoran), dist_dir=proyek_restoran / "x"))
    isi = klien.get("/api/v1/prioritas/restoran").json()
    assert isi["status"] == "selesai"
    assert isi["sumber_label"] == "final"
    n_label = pd.read_csv(proyek_restoran / "data" / "reference" / "labels.csv")["review_id"].nunique()
    assert isi["n_label"] == n_label
    assert any("data contoh" in p for p in isi["peringatan"])

    gudang = ResultRepository(Config.load(root=proyek_restoran).path("paths.db_path"))
    harapan = [(r["restaurant"], r["aspect"], r["rank"], round(r["priority"], 6))
               for r in gudang.load_restaurant_priorities()]
    dari_api = [(r["nama"], p["aspect"], p["rank"], round(p["priority"], 6))
                for r in isi["restoran"] for p in r["prioritas"]]
    assert sorted(dari_api) == sorted(harapan)
    assert all([p["rank"] for p in r["prioritas"]] == [1, 2, 3, 4, 5] for r in isi["restoran"])
    assert sum(r["n_ulasan"] for r in isi["restoran"]) == 200


def test_prioritas_satu_restoran_dan_404(proyek_restoran: Path) -> None:
    klien = TestClient(create_app(Config.load(root=proyek_restoran), dist_dir=proyek_restoran / "x"))
    semua = klien.get("/api/v1/prioritas/restoran").json()["restoran"]
    satu = klien.get(f"/api/v1/prioritas/restoran/{semua[0]['id']}").json()
    assert [r["nama"] for r in satu["restoran"]] == [semua[0]["nama"]]
    assert satu["sumber_label"] == "final"
    assert klien.get("/api/v1/prioritas/restoran/tidak-ada").status_code == 404


def test_tidak_ada_mode_label_pilot(project_root: Path) -> None:
    """Mode label pilot iterasi 1 tidak ada di proposal dan sudah dihapus."""
    assert not (project_root / "config" / "pilot.yaml").exists()


def test_prioritas_restoran_belum_ada_menuntun(tmp_path: Path) -> None:
    root = make_project(tmp_path, n_reviews=60)
    klien = TestClient(create_app(Config.load(root=root), dist_dir=tmp_path / "x"))
    isi = klien.get("/api/v1/prioritas/restoran").json()
    assert isi["status"] == "belum_tersedia"
    assert isi["langkah"].endswith("python -m rra.cli run")
    assert klien.get("/api/v1/prioritas/restoran/r01").status_code == 404


def test_basis_data_enam_tabel_sesuai_erd(tmp_path: Path) -> None:
    """Proposal Gambar 3.8: runs + priorities, phrases, recommendations, predictions, review_severity."""
    import sqlite3

    from rra.storage.repository import ResultRepository

    jalur = ResultRepository(tmp_path / "rra.sqlite").initialize()
    with sqlite3.connect(jalur) as koneksi:
        tabel = {r[0] for r in koneksi.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
    assert tabel == {"runs", "priorities", "phrases", "recommendations", "predictions",
                     "review_severity"}
    with sqlite3.connect(jalur) as koneksi:
        kolom = {r[1] for r in koneksi.execute("PRAGMA table_info(priorities)")}
    # nilai mentah komponen (n_negative = volume, n_phrases = keragaman) disimpan (subbab 2.7)
    assert {"restaurant", "n_negative", "n_phrases", "severity"} <= kolom


def test_basis_data_lama_dipindahkan_tanpa_kehilangan_baris(tmp_path: Path) -> None:
    import sqlite3

    from rra.storage.repository import ResultRepository

    jalur = tmp_path / "lama.sqlite"
    with sqlite3.connect(jalur) as koneksi:
        koneksi.executescript("""
            CREATE TABLE runs (run_id INTEGER PRIMARY KEY, created_at TEXT, model_name TEXT,
                n_reviews INTEGER, weights_json TEXT, timings_json TEXT, config_json TEXT);
            CREATE TABLE priorities (run_id INTEGER, rank INTEGER, aspect TEXT, label TEXT,
                priority REAL, volume REAL, severity REAL, diversity REAL, n_negative INTEGER,
                n_total INTEGER, PRIMARY KEY (run_id, aspect));
            CREATE TABLE restaurant_priorities (run_id INTEGER, restaurant TEXT, n_reviews INTEGER,
                rank INTEGER, aspect TEXT, label TEXT, priority REAL, volume REAL, severity REAL,
                diversity REAL, n_negative INTEGER, n_total INTEGER);
            INSERT INTO runs VALUES (1, 't', 'svm', 10, '{}', '{}', '{}');
            INSERT INTO priorities VALUES (1, 1, 'makanan', 'Makanan', 0.9, 1, 0.8, 1, 4, 6);
            INSERT INTO restaurant_priorities VALUES (1, 'A', 5, 1, 'harga', 'Harga', 0.7, 1, 0.5, 1, 2, 3);
        """)
    gudang = ResultRepository(jalur)
    assert [(r["aspect"], r["n_reviews"]) for r in gudang.load_priorities(1)] == [("makanan", 10)]
    assert [(r["restaurant"], r["aspect"]) for r in gudang.load_restaurant_priorities(1)] == [("A", "harga")]
    with sqlite3.connect(jalur) as koneksi:
        assert not koneksi.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'restaurant_priorities'").fetchone()


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
AKAR = Path(__file__).resolve().parents[1]


@pytest.fixture
def proyek_cfg(tmp_path: Path):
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
def test_halaman_kebutuhan_terbuka_setelah_uji_mutasi(proyek_cfg) -> None:
    laporan = proyek_cfg.path("paths.reports")
    laporan.mkdir(exist_ok=True)
    (laporan / "mutation.txt").write_text("Skor mutasi: 60.38% (ambang 70.0%)\n", encoding="utf-8")
    (laporan / "mutation.json").write_text(json.dumps({"skor": 60.38, "hasil": "gagal"}), encoding="utf-8")
    respons = TestClient(create_app(proyek_cfg), raise_server_exceptions=False).get("/api/v1/kebutuhan")
    assert respons.status_code == 200
    assert {k["kode"]: k["hasil"] for k in respons.json()["kasus"]}["N-04"] == "gagal"


# --------------------------------------------------------------------------- #
# Subbab 3.1.5 dan Gambar 3.8: frasa dan rekomendasi per restoran
# --------------------------------------------------------------------------- #
@pytest.mark.kasus("S-02")
def test_frasa_dan_rekomendasi_per_restoran(proyek_cfg) -> None:
    klien = TestClient(create_app(proyek_cfg))
    restoran = klien.get("/api/v1/prioritas/restoran").json()["restoran"]
    assert any(r["frasa"] for r in restoran)
    ulasan = pd.read_csv(proyek_cfg.path("paths.reviews_file"), dtype=str).set_index("review_id")["restaurant"]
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
    with contextlib.closing(sqlite3.connect(berkas)) as kon, kon:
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


def _ganti_ulasan(cfg) -> None:
    """Tiru keadaan setelah data contoh diganti ulasan asli yang belum dilabeli."""
    berkas = cfg.path("paths.reviews_file")
    frame = pd.read_csv(berkas, dtype=str)
    frame["review_id"] = "asli_" + frame["review_id"]
    frame.to_csv(berkas, index=False)
    (cfg.path("paths.reference") / "dataset_meta.json").write_text(
        json.dumps({"data_contoh": False}), encoding="utf-8")


@pytest.mark.kasus("S-02")
def test_hasil_dan_label_data_contoh_tidak_tampil_sebagai_hasil_penelitian(proyek_cfg) -> None:
    klien = TestClient(create_app(proyek_cfg))
    awal = klien.get("/api/v1/hasil/terakhir").json()
    assert awal["status"] == "selesai" and "data contoh" in awal["peringatan"][0]
    assert klien.get("/api/v1/anotasi").json()["berlabel"] > 0

    _ganti_ulasan(proyek_cfg)
    assert klien.get("/api/v1/hasil/terakhir").json()["status"] == "belum_tersedia"
    assert klien.get("/api/v1/prioritas/restoran").json()["status"] == "belum_tersedia"
    assert klien.get("/api/v1/status").json()["hasil_terakhir"] is None
    anotasi = klien.get("/api/v1/anotasi").json()
    assert (anotasi["berlabel"], anotasi["progres"]) == (0, 0.0)


@pytest.mark.kasus("S-02")
def test_hitung_ulang_tanpa_label_memberi_pesan(proyek_cfg) -> None:
    _ganti_ulasan(proyek_cfg)
    klien = TestClient(create_app(proyek_cfg), raise_server_exceptions=False)
    respons = klien.post("/api/v1/analisis")
    assert respons.status_code == 422
    assert "anotasi" in respons.json()["detail"]
    # kunci dilepas: permintaan berikutnya tidak dianggap "sedang berjalan"
    assert klien.post("/api/v1/analisis").status_code == 422


@pytest.mark.kasus("S-02")
def test_hitung_ulang_mengirim_peringkat(proyek_cfg) -> None:
    baru = TestClient(create_app(proyek_cfg)).post("/api/v1/analisis").json()
    assert baru["hasil"]["run"]["run_id"] == baru["run_id"]
    assert len(baru["hasil"]["prioritas"]) == 5
