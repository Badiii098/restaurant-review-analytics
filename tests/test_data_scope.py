"""Cakupan data penelitian: 25 kandidat Jabodetabek dan 8 restoran sampel."""

from __future__ import annotations

import pytest

from pathlib import Path

from rra.io_layer.scope import (
    alokasi_strata,
    load_active_restaurants,
    load_candidates,
    periksa_sampel,
    shortfall,
)

pytestmark = pytest.mark.kasus("U-09")

ROOT = Path(__file__).resolve().parents[1]
RESTAURANTS = ROOT / "config" / "restaurants.csv"


def test_dua_puluh_lima_kandidat_ditelusuri() -> None:
    kandidat = load_candidates(RESTAURANTS)
    assert len(kandidat) == 25 and len({row["kode"] for row in kandidat}) == 25


def test_restoran_aktif_terverifikasi_di_maps() -> None:
    """``aktif`` = 1 hanya untuk tempat yang jumlah ulasannya di Google Maps tercatat."""
    aktif = {row["kode"] for row in load_active_restaurants(RESTAURANTS)}
    tercatat = {row["kode"] for row in load_candidates(RESTAURANTS) if row["ulasan_maps"]}
    assert aktif == tercatat


#: Tabel 3.1 proposal final — sampel tetap, tidak dipilih ulang otomatis.
SAMPEL_PROPOSAL = {"r01", "r02", "r04", "r07", "r09", "r13", "r17", "r25"}


def test_sampel_sama_dengan_tabel_3_1_proposal() -> None:
    """Kolom ``sampel`` (8 restoran Tabel 3.1) adalah bagian dari ``aktif``."""
    from rra.io_layer.scope import load_sample

    sampel = load_sample(RESTAURANTS)
    kandidat = {row["kode"] for row in load_active_restaurants(RESTAURANTS)}
    assert {row["kode"] for row in sampel} == SAMPEL_PROPOSAL
    assert kandidat >= SAMPEL_PROPOSAL
    assert all(0 < int(row["target_sampel"]) <= 625 for row in sampel)
    assert sum(int(row["target_sampel"]) for row in sampel) == 3288


def test_shortfall_melaporkan_kekurangan_tanpa_galat() -> None:
    aktif = [{"kode": "r10", "target_ulasan": "280"}, {"kode": "r01", "target_ulasan": "280"},
             {"kode": "r99", "target_ulasan": "280"}]
    hasil = {row["kode"]: row for row in shortfall(aktif, {"r10": 228, "r01": 400})}
    assert hasil["r10"]["kurang"] == 52
    assert hasil["r01"]["kurang"] == 0
    assert hasil["r99"] == {"kode": "r99", "target": 280, "terkumpul": 0, "kurang": 280}


# --- Pemilihan sampel delapan restoran (purposive, kriteria tertulis) -------
import csv  # noqa: E402
import json  # noqa: E402

from rra.config import Config  # noqa: E402
from rra.io_layer.scope import (  # noqa: E402
    hitung_ulasan_dalam_rentang,
    load_sample,
    target_per_restoran,
)


def _sampel(n: int = 8, **ubah: str) -> list[dict]:
    baris = [{"kode": f"r{i:02d}", "kategori": f"K{i}", "aktif": "1", "ulasan_maps": "300"}
             for i in range(1, n + 1)]
    baris[0].update(ubah)
    return baris


KRITERIA = {"n": 8, "min_ulasan": 300, "maks_per_kategori": 1}


def test_sampel_memenuhi_kriteria_proposal() -> None:
    """Subbab 3.1.3: aktif, minimal 300 ulasan di Google Maps, satu restoran per kategori."""
    cfg = Config.load(root=ROOT)
    assert {k: int(cfg.get(f"sampling.{k}")) for k in ("min_ulasan", "maks_per_kategori")} == {
        "min_ulasan": 300, "maks_per_kategori": 1}
    assert periksa_sampel(load_sample(RESTAURANTS), **KRITERIA) == []


def test_periksa_sampel_di_batas_kriteria_lolos() -> None:
    assert periksa_sampel(_sampel(), **KRITERIA) == []


@pytest.mark.parametrize(("ubah", "pesan"), [
    ({"aktif": "0"}, "r01: tidak aktif"),
    ({"ulasan_maps": "299"}, "r01: 299 ulasan, minimal 300"),
    ({"ulasan_maps": ""}, "r01: ulasan_maps belum diisi"),
    ({"kategori": "K2"}, "kategori K2: r01, r02 (maksimal 1)"),
])
def test_periksa_sampel_melaporkan_pelanggaran(ubah: dict, pesan: str) -> None:
    assert periksa_sampel(_sampel(**ubah), **KRITERIA) == [pesan]


def test_periksa_sampel_jumlah_kurang() -> None:
    assert periksa_sampel(_sampel(7), **KRITERIA) == ["jumlah sampel 7, seharusnya 8"]


def test_target_dibatasi_625() -> None:
    assert target_per_restoran(900, 625) == 625
    assert target_per_restoran(380, 625) == 380


def test_load_sample_tanpa_kolom_kosong(tmp_path: Path) -> None:
    berkas = tmp_path / "r.csv"
    berkas.write_text("kode,nama,aktif\nr01,A,1\n", encoding="utf-8")
    assert load_sample(berkas) == []
    berkas.write_text("kode,nama,aktif,sampel\nr01,A,1,1\nr02,B,1,0\n", encoding="utf-8")
    assert [r["kode"] for r in load_sample(berkas)] == ["r01"]


def test_hitung_ulasan_dalam_rentang(tmp_path: Path) -> None:
    baris = [{"review_id": "a", "teks": "enak sekali", "tanggal": "2020-05-01"},
             {"review_id": "b", "teks": "pelayanan ramah", "tanggal": "2021-01-02"},
             {"review_id": "c", "teks": "parkir sempit", "tanggal": "2026-12-31"},
             {"review_id": "d", "teks": "", "tanggal": "2024-01-01"},          # tanpa teks
             {"review_id": "b", "teks": "pelayanan ramah", "tanggal": "2021-01-02"},  # duplikat
             {"review_id": "e", "teks": "harga mahal"}]                         # tanggal tak terbaca
    (tmp_path / "r01_hasil.jsonl").write_text(
        "\n".join(json.dumps(b) for b in baris) + "\n", encoding="utf-8")
    assert hitung_ulasan_dalam_rentang(tmp_path, (2021, 2026)) == {"r01": 2}
    assert hitung_ulasan_dalam_rentang(tmp_path / "tidak-ada", (2021, 2026)) == {}


def test_sampel_sesuai_konfigurasi() -> None:
    cfg = Config.load(root=ROOT)
    assert int(cfg.get("sampling.n_restoran")) == 8
    with RESTAURANTS.open(encoding="utf-8", newline="") as handle:
        kolom = csv.DictReader(handle).fieldnames or []
    if "sampel" in kolom:
        assert len(load_sample(RESTAURANTS)) == 8


def test_skrip_pilih_restoran_memeriksa_tanpa_mengubah_daftar(tmp_path: Path) -> None:
    import shutil
    import subprocess
    import sys

    (tmp_path / "config").mkdir()
    for nama in ("default.yaml", "model_svm.yaml", "restaurants.csv"):
        shutil.copy(ROOT / "config" / nama, tmp_path / "config" / nama)
    daftar = tmp_path / "config" / "restaurants.csv"
    perintah = [sys.executable, str(ROOT / "scripts" / "pilih_restoran.py"), "--root", str(tmp_path)]
    sebelum = daftar.read_bytes()
    assert subprocess.run(perintah, capture_output=True, text=True).returncode == 0
    assert daftar.read_bytes() == sebelum

    daftar.write_bytes(sebelum.replace(b"Masakan Jepang", b"Martabak"))
    proses = subprocess.run(perintah, capture_output=True, text=True)
    assert proses.returncode == 1 and "kategori Martabak: r07, r25" in proses.stderr


# --- Temuan tinjauan akhir ----------------------------------------------------
from rra.io_layer.scope import ambil_berstrata, ringkas_sampel  # noqa: E402


def test_sampel_ditetapkan_tanpa_data_mentah_memakai_target_tersimpan(tmp_path: Path) -> None:
    baris = ["kode,nama,kota,kategori,target_ulasan,aktif,sampel,target_sampel"]
    baris += [f"r{i:02d},R{i},Jakarta,K{i},280,1,{1 if i <= 8 else 0},{300 if i <= 8 else ''}" for i in range(1, 11)]
    daftar = tmp_path / "restaurants.csv"
    daftar.write_text("\n".join(baris) + "\n", encoding="utf-8")
    hasil = ringkas_sampel(daftar, tmp_path / "tidak-ada", n=8, rentang=(2021, 2026),
                           maks_per_kategori=1, batas=625)
    assert hasil["ditetapkan"] is True
    assert [r["target"] for r in hasil["restoran"]] == [300] * 8
    assert all(r["tersedia"] is None for r in hasil["restoran"])
    assert hasil["target_total"] == 2400


def test_ambil_berstrata_proporsional_dan_lengkap() -> None:
    import pandas as pd

    frame = pd.DataFrame({"review_id": range(1000),
                          "restaurant": ["A"] * 600 + ["B"] * 300 + ["C"] * 100})
    hasil = ambil_berstrata(frame, 500, "restaurant", seed=42)
    assert len(hasil) == 500 and hasil["review_id"].is_unique
    assert hasil["restaurant"].value_counts().to_dict() == {"A": 300, "B": 150, "C": 50}
    assert ambil_berstrata(frame, 500, "restaurant", seed=42)["review_id"].tolist() == hasil["review_id"].tolist()


def test_alokasi_strata_proporsional() -> None:
    assert alokasi_strata({"1-2": 10, "3": 10, "4-5": 80}) == {"1-2": 2, "3": 2, "4-5": 16}


def test_alokasi_strata_minimal_dua_per_kelompok() -> None:
    hasil = alokasi_strata({"1-2": 3, "3": 5, "4-5": 92})
    assert hasil == {"1-2": 2, "3": 2, "4-5": 16}
    assert sum(hasil.values()) == 20


def test_alokasi_strata_sisa_ke_kelompok_terbesar() -> None:
    hasil = alokasi_strata({"1-2": 25, "3": 25, "4-5": 50})
    assert hasil == {"1-2": 5, "3": 5, "4-5": 10}
    hasil = alokasi_strata({"1-2": 30, "3": 30, "4-5": 40})
    assert hasil == {"1-2": 6, "3": 6, "4-5": 8}


def test_alokasi_strata_dibatasi_jumlah_tersedia() -> None:
    hasil = alokasi_strata({"1-2": 1, "3": 4, "4-5": 95})
    assert hasil["1-2"] == 1
    assert sum(hasil.values()) == 20
