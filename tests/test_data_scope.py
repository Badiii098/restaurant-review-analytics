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
    assert sum(int(row["target_sampel"]) for row in sampel) == 2970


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
    assert subprocess.run(perintah, capture_output=True, text=True, encoding="utf-8").returncode == 0
    assert daftar.read_bytes() == sebelum

    daftar.write_bytes(sebelum.replace(b"Masakan Jepang", b"Martabak"))
    proses = subprocess.run(perintah, capture_output=True, text=True, encoding="utf-8")
    assert proses.returncode == 1 and "kategori Martabak: r07, r25" in proses.stderr


# --- Temuan tinjauan akhir ----------------------------------------------------
from rra.io_layer.scope import ambil_berstrata, ringkas_sampel  # noqa: E402
import shutil
import subprocess
import sys
from datetime import date
from rra.io_layer.akuisisi import (
    AMBANG_COCOK,
    alasan_berhenti_habis,
    baca_jsonl,
    baca_meta,
    batasi,
    hitung_tersedia,
    jumlah_dari_teks,
    ke_kontrak,
    kecocokan_nama,
    lewat_batas_tahun,
    perlu_diulang,
    rekap,
    tabel_markdown,
    tandai,
)
from rra.io_layer.bahasa import balasan_pemilik, bukan_indonesia
from rra.io_layer.loader import ReviewLoader
import importlib.util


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


# --------------------------------------------------------------------------- #
# Hasil pengambilan data ke kontrak ulasan mentah dan rekap Tabel 3.1 (FR-01)
# --------------------------------------------------------------------------- #
RENTANG = (2021, 2026)


def _tulis(folder: Path, kode: str, baris: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{kode}_hasil.jsonl").write_text(
        "".join(json.dumps({"kode_restoran": kode, **b}) + "\n" for b in baris), encoding="utf-8")


def _contoh(folder: Path) -> None:
    _tulis(folder, "r01", [
        {"review_id": "a", "rating": 5, "teks": "Enak!", "tanggal": "2025-03-01"},
        {"review_id": "b", "rating": 1, "teks": "", "tanggal": "2025-03-02"},
        {"review_id": "c", "rating": 4, "teks": "👍👍 !!", "tanggal": "2025-03-03"},
        {"review_id": "a", "rating": 5, "teks": "Enak!", "tanggal": "2025-03-01"},
        {"review_id": "d", "rating": 5, "teks": "enak", "tanggal": "2025-03-01"},
        {"review_id": "e", "rating": 2, "teks": "Lama", "tanggal": "2020-12-31"},
        {"review_id": "f", "rating": 3, "teks": "Biasa", "tanggal": "2021-01-01"},
        {"review_id": "g", "rating": 4,
         "teks": "(Diterjemahkan oleh Google) Makanan enak (Asli) Good food", "tanggal": "2024-01-01"},
        {"review_id": "h", "rating": 2, "teks": "Antri lama", "tanggal": None},
        {"review_id": "i", "rating": 5, "tanggal": "2024-01-01",
         "teks": "Terima kasih atas reviewnya, Bapak/Ibu Fulan. Kami tunggu kedatangannya kembali."},
        {"review_id": "j", "rating": 5, "teks": "Great food and nice place", "tanggal": "2024-01-01"},
    ])


def test_setiap_jenis_ulasan_tak_sah_ditandai_bukan_dihapus(tmp_path: Path) -> None:
    _contoh(tmp_path)
    bertanda = {r["review_id"] + str(i): r for i, r in enumerate(tandai(baca_jsonl(tmp_path), RENTANG))}
    assert len(bertanda) == 11
    sah = sorted(r["review_id"] for r in bertanda.values() if r["sah"])
    assert sah == ["a", "f"]
    tanda = {k: [t for t in ("tanpa_teks", "hanya_simbol", "duplikat", "luar_rentang",
                             "terjemahan_google", "balasan_pemilik", "bukan_indonesia") if r[t]] for k, r in bertanda.items()}
    assert tanda["b1"] == ["tanpa_teks"]
    assert tanda["c2"] == ["hanya_simbol"]
    assert tanda["a3"] == ["duplikat"]          # review_id sama
    assert tanda["d4"] == ["duplikat"]          # isi sama: rating, tanggal, teks ternormalisasi
    assert tanda["e5"] == ["luar_rentang"]
    assert tanda["g7"] == ["terjemahan_google"]
    assert tanda["h8"] == ["luar_rentang"]      # tanggal tak terbaca
    assert tanda["i9"] == ["balasan_pemilik"]
    assert tanda["j10"] == ["bukan_indonesia"]


@pytest.mark.parametrize(("teks", "balasan"), [
    ("Dear Bapak/Ibu Fulan Terima kasih atas ulasan yang telah diberikan.", True),
    ("Dear Bapak/Ibu Fulan, Mohon maaf atas ketidaknyamanan yang dialami.", True),
    ("Terima kasih atas reviewnya, Bapak/Ibu Fulan.", True),
    ("Terima kasih mas Dzaky sudah ramah sekali kepada pelanggan", False),
    ("Halo Sushi Lover, pramusajinya ramah kepada pelanggan, suasananya nyaman", False),
    ("Bapak ibu saya suka makan di sini, terima kasih", False),
])
def test_balasan_pemilik_dibedakan_dari_ulasan(teks: str, balasan: bool) -> None:
    assert balasan_pemilik(teks) is balasan


@pytest.mark.parametrize(("teks", "asing"), [
    ("Good food and nice place", True),
    ("The best martabak in Jakarta", True),
    ("美味しいです", True),
    ("Recommended 👍", False),
    ("top mantap is the best", False),                       # campur kode
    ("Rasa biasa saja. Harga juga average. Maybe next time", False),
    ("𝐌𝐚𝐤𝐚𝐧𝐚𝐧 𝐞𝐧𝐚𝐤", False),                          # huruf hias tetap bahasa Indonesia
    ("pempek", False),
])
def test_bahasa_selain_indonesia_ditandai_campur_kode_diterima(teks: str, asing: bool) -> None:
    assert bukan_indonesia(teks) is asing


def test_ulasan_pendek_tetap_sah() -> None:
    baris = [{"review_id": "x", "kode": "r01", "text": "ok", "date": "2023-01-01",
              "rating": 4.0}]
    assert tandai(baris, RENTANG)[0]["sah"]


def test_batas_mengambil_ulasan_sah_terbaru_dan_deterministik() -> None:
    baris = [{"review_id": f"id{i:04d}", "kode": "r01", "text": f"ulasan {i}",
              "date": f"202{1 + i % 6}-0{1 + i % 9}-1{i % 10}", "rating": 4.0}
             for i in range(900)]
    bertanda = tandai(baris, RENTANG)
    dipakai = batasi(bertanda, 625)
    assert len(dipakai) == 625
    tanggal_dipakai = min(r["date"] for r in dipakai)
    assert all(r["date"] <= tanggal_dipakai for r in bertanda if r not in dipakai)
    assert [r["review_id"] for r in batasi(list(reversed(bertanda)), 625)] == \
        [r["review_id"] for r in dipakai]


def test_restoran_di_bawah_batas_memakai_semua_dan_hanya_sampel(tmp_path: Path) -> None:
    _contoh(tmp_path / "a")
    _tulis(tmp_path / "a", "r02", [{"review_id": f"z{i}", "teks": f"mantap {i}",
                                    "tanggal": "2026-06-01"} for i in range(3)])
    bertanda = tandai(baca_jsonl(tmp_path / "a"), RENTANG)
    assert hitung_tersedia(bertanda) == {"r01": 2, "r02": 3}
    dipakai = batasi(bertanda, 625, restoran=["r02"])
    assert {r["kode"] for r in dipakai} == {"r02"} and len(dipakai) == 3
    ringkas = rekap([{"kode": "r01", "nama": "A"}, {"kode": "r02", "nama": "B"}],
                    bertanda, dipakai, 625, ["r02"])
    assert (ringkas[0]["mentah"], ringkas[0]["tersedia"], ringkas[0]["dipakai"]) == (11, 2, 0)
    assert (ringkas[1]["tersedia"], ringkas[1]["target"], ringkas[1]["sampel"]) == (3, 3, True)


def test_keluaran_memenuhi_kontrak_tanpa_penulis(tmp_path: Path) -> None:
    _contoh(tmp_path)
    kontrak = ke_kontrak(batasi(tandai(baca_jsonl(tmp_path), RENTANG), 625), {"r01": "Sate A"})
    assert {r["restaurant"] for r in kontrak} == {"Sate A"}
    assert all(set(r) == {"review_id", "text", "rating", "date", "restaurant"} for r in kontrak)
    berkas = tmp_path / "reviews.csv"
    with berkas.open("w", encoding="utf-8", newline="") as handle:
        penulis = csv.DictWriter(handle, fieldnames=list(kontrak[0]))
        penulis.writeheader()
        penulis.writerows(kontrak)
    ulasan = ReviewLoader.from_csv(berkas)
    assert [u.review_id for u in ulasan] == ["a", "f"]


def _proyek(tmp_path: Path, sampel: bool) -> Path:
    (tmp_path / "config").mkdir()
    for nama in ("default.yaml", "model_svm.yaml"):
        shutil.copy(ROOT / "config" / nama, tmp_path / "config" / nama)
    kepala = "kode,nama,query,kota,kategori,target_ulasan,aktif" + (",sampel,target_sampel" if sampel else "")
    isi = [kepala, "r01,Satu,q,Jakarta,K1,280,1" + (",1,2" if sampel else ""),
           "r02,Dua,q,Bogor,K2,280,1" + (",0," if sampel else "")]
    (tmp_path / "config" / "restaurants.csv").write_text("\n".join(isi) + "\n", encoding="utf-8")
    _contoh(tmp_path / "data" / "raw" / "maps")
    return tmp_path


def _jalankan_siapkan(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "scraping" / "siapkan_ulasan.py"),
                           "--root", str(root)], capture_output=True, text=True, encoding="utf-8")


def test_skrip_tanpa_sampel_menulis_rekap_saja(tmp_path: Path) -> None:
    root = _proyek(tmp_path, sampel=False)
    proses = _jalankan_siapkan(root)
    assert proses.returncode == 2, proses.stderr
    assert "kolom sampel" in proses.stderr
    assert (root / "reports" / "rekap_restoran.csv").exists()
    assert not (root / "data" / "raw" / "reviews.csv").exists()


def test_skrip_dengan_sampel_menulis_kontrak_dan_tabel(tmp_path: Path) -> None:
    root = _proyek(tmp_path, sampel=True)
    proses = _jalankan_siapkan(root)
    assert proses.returncode == 0, proses.stderr
    ulasan = ReviewLoader.from_csv(root / "data" / "raw" / "reviews.csv")
    assert len(ulasan) == 2 and {u.restaurant for u in ulasan} == {"Satu"}
    tabel = (root / "reports" / "tabel_3_1.md").read_text(encoding="utf-8")
    assert "| r01 | Satu | Jakarta | K1 | 2 | 2 |" in tabel
    meta = json.loads((root / "data" / "reference" / "dataset_meta.json").read_text(encoding="utf-8"))
    assert meta["data_contoh"] is False
    audit = (root / "data" / "processed" / "scraping" / "ulasan_bertanda.csv").read_text(encoding="utf-8")
    assert audit.count("\n") == 12 and "Budi" not in audit


def test_aturan_berhenti_butuh_ulasan_lama_beruntun() -> None:
    lama, baru = date(2020, 12, 1), date(2021, 1, 1)
    assert not lewat_batas_tahun([lama] * 19, 2021)
    assert not lewat_batas_tahun([lama] * 19 + [baru], 2021)      # "Diperbarui" tak urut
    assert lewat_batas_tahun([baru] * 5 + [lama] * 20, 2021)
    assert lewat_batas_tahun([lama] * 10 + [None] * 7 + [lama] * 10, 2021)   # None diabaikan
    assert not lewat_batas_tahun([baru] * 40, 2021)
    assert lewat_batas_tahun([lama], 2021, beruntun=1)


def test_kolom_terjemahan_dari_scraper_ditandai(tmp_path: Path) -> None:
    _tulis(tmp_path, "r01", [
        {"review_id": "t", "rating": 5, "teks": "Makanan enak", "tanggal": "2024-01-01",
         "terjemahan": 1},
        {"review_id": "u", "rating": 5, "teks": "Makanan enak sekali", "tanggal": "2024-01-01",
         "terjemahan": 0},
    ])
    bertanda = {r["review_id"]: r for r in tandai(baca_jsonl(tmp_path), RENTANG)}
    assert bertanda["t"]["terjemahan_google"] and not bertanda["t"]["sah"]
    assert bertanda["u"]["sah"]


def test_batas_pengaman_ditulis_sebagai_batas_bawah(tmp_path: Path) -> None:
    _tulis(tmp_path, "r01", [{"review_id": f"p{i}", "teks": f"enak {i}", "tanggal": "2025-01-01"}
                             for i in range(4)])
    _tulis(tmp_path, "r02", [{"review_id": f"q{i}", "teks": f"enak {i}", "tanggal": "2025-01-01"}
                             for i in range(2)])
    (tmp_path / "r01_hasil.meta.json").write_text(json.dumps({"kode": "r01", "berhenti": "batas_pengaman"}))
    (tmp_path / "r02_hasil.meta.json").write_text(json.dumps({"kode": "r02", "berhenti": "batas_tahun"}))
    meta = baca_meta(tmp_path)
    assert set(meta) == {"r01", "r02"}
    bertanda = tandai(baca_jsonl(tmp_path), RENTANG)
    ringkas = rekap([{"kode": "r01", "nama": "A"}, {"kode": "r02", "nama": "B"}],
                    bertanda, batasi(bertanda, 625), 625, ["r01", "r02"], meta)
    assert [(r["berhenti"], r["tersedia_batas_bawah"]) for r in ringkas] == \
        [("batas_pengaman", True), ("batas_tahun", False)]
    tabel = tabel_markdown(ringkas, RENTANG, 625)
    assert "| r01 | A |  |  | ≥4 | 4 |" in tabel and "| r02 | B |  |  | 2 | 2 |" in tabel
    assert "| ≥6 | 6 |" in tabel and "batas bawah" in tabel
    assert "≥" not in tabel_markdown(ringkas[1:], RENTANG, 625)


def test_jumlah_google_dan_alasan_habis_atau_macet() -> None:
    assert jumlah_dari_teks("(1.234)") == 1234
    assert jumlah_dari_teks("1,234 ulasan") == 1234
    assert jumlah_dari_teks("12.345\u00a0ulasan") == 12345
    assert jumlah_dari_teks("") is None and jumlah_dari_teks(None) is None
    assert alasan_berhenti_habis(950, 1000) == "habis"
    assert alasan_berhenti_habis(400, 1000) == "macet"
    assert alasan_berhenti_habis(5, None) == "habis_tanpa_total"


def test_kecocokan_nama_tempat() -> None:
    assert kecocokan_nama("Bakmi GM Plaza Senayan", "Bakmi GM - Plaza Senayan") >= AMBANG_COCOK
    assert kecocokan_nama("Sushi Tei Plaza Senayan", "sushi tei plaza senayan") == 1.0
    assert kecocokan_nama("Solaria Grand Indonesia", "Leko Grand Indonesia") < AMBANG_COCOK
    assert kecocokan_nama("Pempek Bung Cikini", "Pempek Bung Ama") < AMBANG_COCOK
    assert kecocokan_nama("", "") == 0.0 and kecocokan_nama("Sushi Tei", None) == 0.0


def test_habis_tanpa_total_adalah_batas_bawah(tmp_path: Path) -> None:
    _tulis(tmp_path, "r01", [{"review_id": "p", "teks": "enak", "tanggal": "2025-01-01"}])
    (tmp_path / "r01_hasil.meta.json").write_text(
        json.dumps({"kode": "r01", "status": "habis_tanpa_total", "berhenti": "habis_tanpa_total"}))
    bertanda = tandai(baca_jsonl(tmp_path), RENTANG)
    ringkas = rekap([{"kode": "r01", "nama": "A"}], bertanda, [], 625, (), baca_meta(tmp_path))
    assert ringkas[0]["tersedia_batas_bawah"]


def test_perlu_diulang_membaca_status_meta() -> None:
    kandidat = [{"kode": k} for k in ("r01", "r02", "r03", "r04", "r05")]
    meta = {"r01": {"status": "ok"}, "r02": {"status": "batas_pengaman"},
            "r03": {"status": "tempat_tidak_cocok"}}
    assert perlu_diulang(kandidat, {"r01", "r02", "r04"}, meta) == \
        [("r03", "tempat_tidak_cocok"), ("r05", "belum_di_scrape")]


def test_tanggal_perkiraan_di_batas_rentang_ditandai() -> None:
    """Proposal 3.1.3: ulasan yang perkiraan tanggalnya di batas rentang tahun ditandai."""
    from rra.io_layer.akuisisi import di_batas_rentang

    # "5 tahun lalu" ≈ 2021-12-15: jendela ±365 hari melintasi 1 Januari 2021
    assert di_batas_rentang("2021-12-15", "5 tahun lalu", "relative", RENTANG)
    # "1 minggu lalu" dari Januari 2027 ≈ 2026-12-28: melintasi 31 Desember 2026
    assert di_batas_rentang("2026-12-28", "1 minggu lalu", "relative", RENTANG)
    # di tengah rentang, atau tanggal pasti, tidak ditandai
    assert not di_batas_rentang("2024-06-01", "2 tahun lalu", "relative", RENTANG)
    assert not di_batas_rentang("2021-01-02", "2 Jan 2021", "exact", RENTANG)


def test_tanda_batas_tidak_mengeluarkan_ulasan(tmp_path: Path) -> None:
    _tulis(tmp_path, "r01", [{"review_id": "x", "rating": 4, "teks": "Enak sekali", "tanggal": "2021-06-01",
                              "tanggal_teks": "5 tahun lalu", "tanggal_presisi": "relative"}])
    r = tandai(baca_jsonl(tmp_path), RENTANG)[0]
    assert r["tanggal_di_batas"] and r["sah"]


# --------------------------------------------------------------------------- #
# Aturan berhenti pengambil data pada panel ulasan tiruan (FR-01)
# --------------------------------------------------------------------------- #
HARI_INI = date(2026, 12, 7)


JEDA = (0.05, 0.08)


def _modul():
    spec = importlib.util.spec_from_file_location(
        "scrape_maps_uji", ROOT / "scripts" / "scraping" / "scrape_maps.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _tanggal(i: int, n_baru: int) -> str:
    """Kartu ke-i: n_baru pertama dalam rentang (urut menurun), sisanya "6 tahun lalu"."""
    if i >= n_baru:
        return "6 tahun lalu"
    if i < 4:
        return f"{i + 1} minggu lalu"
    return f"{1 + (i * 5) // n_baru} tahun lalu"   # 1..5 tahun lalu, menurun


def _kartu(n: int, n_baru: int) -> list[dict]:
    kartu = []
    for i in range(n):
        k = {"id": f"rv{i:04d}", "tgl": _tanggal(i, n_baru), "teks": f"ulasan nomor {i}"}
        if i % 7 == 3:
            k["teks"] = ""                                  # ulasan rating saja
        if i == 2:
            k["teks"], k["penuh"] = "Makanannya enak tapi…", "Makanannya enak tapi parkir sempit sekali"
        if i == 5:
            k["terjemahan"] = True
        if i in (3, 4):                                      # 3 tanpa teks, 4 berteks
            k["balasan"] = "Terima kasih atas reviewnya, Bapak/Ibu Fulan."
        kartu.append(k)
    return kartu


HTML = """<!doctype html><html><body>
<div id="panel" style="height:420px; overflow-y:auto; width:600px"></div>
<script>
const KARTU = %s;
let dimuat = 0;
function muat() {
  const panel = document.getElementById('panel');
  for (const k of KARTU.slice(dimuat, dimuat + 20)) {
    const d = document.createElement('div');
    d.setAttribute('data-review-id', k.id);
    d.style.height = '110px';
    d.innerHTML = `<div class="d4r55">Penulis ${k.id}</div>
      <span role="img" aria-label="5 bintang"></span>
      <span class="rsqaWe">${k.tgl}</span>
      <div data-review-id="${k.id}"><span class="wiI7pd">${k.teks}</span></div>
      ${k.penuh ? '<button class="w8nwRe" aria-label="Lihat lainnya">Lainnya</button>' : ''}
      ${k.terjemahan ? '<span>Diterjemahkan oleh Google</span>' : ''}
      ${k.balasan ? `<div><div><span>Tanggapan dari pemilik</span></div>
        <div class="wiI7pd">${k.balasan}</div></div>` : ''}`;
    if (k.penuh) d.querySelector('button').onclick = (e) => {
      d.querySelector('.wiI7pd').innerText = k.penuh; e.target.setAttribute('aria-expanded', 'true');
    };
    panel.appendChild(d);
  }
  dimuat = Math.min(dimuat + 20, KARTU.length);
}
muat();
document.getElementById('panel').addEventListener('wheel', () => setTimeout(muat, 20));
</script></body></html>"""


@pytest.fixture(scope="module")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception as exc:
            pytest.skip(f"Chromium Playwright tidak tersedia: {exc}")
        yield b
        b.close()


def _jalankan(browser, kartu: list[dict], **opsi):
    sm = _modul()
    page = browser.new_page(viewport={"width": 800, "height": 600})
    page.set_content(HTML % json.dumps(kartu))
    bawaan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 200,
              "hari_ini": HARI_INI, "jeda": JEDA, "verbose": False}
    data, stat = sm.kumpulkan(page, **{**bawaan, **opsi})
    page.close()
    return data, stat


def test_berhenti_setelah_ulasan_sebelum_2021_dan_simpan_semua_kartu(browser) -> None:
    kartu = _kartu(300, n_baru=150)
    data, stat = _jalankan(browser, kartu)
    assert stat["berhenti"] == "batas_tahun"
    assert 170 <= len(data) < 300                      # tidak menggulir sampai habis
    per_teks = {d["teks"]: d for d in data if d["teks"]}
    # seluruh ulasan berteks dalam rentang terambil
    assert all(k["teks"] in per_teks for k in kartu[:150] if k["teks"] and not k.get("penuh"))
    tanpa_teks = [k for k in data if not k["teks"]]
    assert tanpa_teks and len(tanpa_teks) == sum(1 for k in kartu[:len(data)] if not k["teks"])
    assert "Makanannya enak tapi parkir sempit sekali" in per_teks
    assert per_teks["ulasan nomor 5"]["terjemahan"] == 1 and per_teks["ulasan nomor 6"]["terjemahan"] == 0
    # proposal 3.1.3: hanya teks, rating, tanggal; tanpa nama penulis maupun ID Google
    assert all(set(d) == {"urut", "rating_label", "tanggal_teks", "teks", "terjemahan"} for d in data)
    assert not any("Penulis" in str(v) or "rv0" in str(v) for d in data for v in d.values())
    # balasan pemilik (menyebut nama pelanggan) tidak pernah terbaca sebagai ulasan
    assert not any("Fulan" in d["teks"] for d in data) and data[3]["teks"] == ""
    assert data[4]["teks"] == "ulasan nomor 4"
    assert stat["tanggal_tertua"] < "2021-01-01" and stat["kartu"] == len(data)


def test_batas_pengaman_dan_daftar_habis(browser) -> None:
    _, stat = _jalankan(browser, _kartu(300, n_baru=300), maks_kartu=50)
    assert stat["berhenti"] == "batas_pengaman" and 50 <= stat["kartu"] < 80

    _, stat = _jalankan(browser, _kartu(60, n_baru=60), jumlah_google=60)
    assert stat["berhenti"] == "habis" and stat["kartu"] == 60

    _, stat = _jalankan(browser, _kartu(60, n_baru=60))      # total Google tak terbaca
    assert stat["berhenti"] == "habis_tanpa_total"

    _, stat = _jalankan(browser, _kartu(60, n_baru=60), jumlah_google=500)
    assert stat["berhenti"] == "macet"


def test_mode_pilot_berhenti_di_target_berteks(browser) -> None:
    data, stat = _jalankan(browser, _kartu(300, n_baru=300), target=30)
    assert stat["berhenti"] == "target"
    assert sum(1 for k in data if k["teks"]) >= 30


def test_checkpoint_dipanggil_selama_pengambilan(browser) -> None:
    panggilan = []
    _jalankan(browser, _kartu(120, n_baru=120),
              simpan_antara=lambda data, stat: panggilan.append(len(data)), tiap=40)
    assert panggilan and panggilan == sorted(panggilan)


def test_status_dari_alasan_berhenti() -> None:
    sm = _modul()
    assert sm.status_dari("batas_tahun", [1]) == "ok"
    assert sm.status_dari("habis", [1]) == "ok"
    assert sm.status_dari("batas_pengaman", [1]) == "batas_pengaman"
    assert sm.status_dari("macet", [1]) == "macet"
    assert sm.status_dari("batas_tahun", [1], terurut=False) == "tidak_terurut"
    assert sm.status_dari("habis", []) == "kosong"


def test_tempat_dicocokkan_dengan_nama_terverifikasi() -> None:
    sm = _modul()
    assert sm.cek_tempat({"nama": "Solaria Grand Indonesia"}, "Leko Grand Indonesia")["cocok"] is False
    assert sm.cek_tempat({"nama": "Bakmi GM Plaza Senayan"}, "Bakmi GM - Plaza Senayan")["cocok"]
    # nama_maps hasil verifikasi menjadi acuan, walau berbeda dari nama di daftar kandidat
    baris = {"nama": "Bebek Kaleyo Bekasi", "nama_maps": "Bebek Kaleyo Jatiasih"}
    assert sm.cek_tempat(baris, "Bebek Kaleyo Jatiasih")["skor"] == 1.0
    assert sm.cek_tempat(baris, "")["cocok"] is False


def test_restoran_tanpa_url_dilewati_tanpa_membuka_halaman() -> None:
    sm = _modul()
    aturan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 10}
    hasil = sm.ambil_restoran(None, {"kode": "r01", "nama": "A", "query": "A", "url": ""}, aturan)
    assert hasil["status"] == "url_belum_diverifikasi" and hasil["data"] == []


def test_halaman_tempat_lain_ditolak(browser) -> None:
    import http.server
    import threading

    halaman = ('<html><body><h1>Leko Grand Indonesia</h1><div role="tab">Ulasan</div>'
               '<div class="F7nice"><span aria-label="1.234 ulasan">(1.234)</span></div></body></html>')

    class Penangan(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(halaman.encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Penangan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        sm = _modul()
        page = browser.new_page()
        aturan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 10}
        baris = {"kode": "r03", "nama": "Solaria Grand Indonesia", "query": "x",
                 "url": f"http://127.0.0.1:{server.server_port}/maps/place/x"}
        hasil = sm.ambil_restoran(page, baris, aturan)
        page.close()
    finally:
        server.shutdown()
    assert hasil["status"] == "tempat_tidak_cocok" and hasil["data"] == []
    assert hasil["info"]["nama"] == "Leko Grand Indonesia"
    assert hasil["info"]["jumlah_ulasan_teks"] == "(1.234)"


def test_tulis_hasil_tidak_mencampur_tempat_dan_tidak_menimpa_saat_gagal(tmp_path: Path) -> None:
    sm = _modul()
    sm.RAW_DIR = tmp_path
    aturan = {"sampai_tahun": 2021, "maks_kartu": 3000}
    lama = [{"review_id": f"x{i}", "nama_tempat_maps": "Leko Grand Indonesia", "teks": "a"} for i in range(3)]
    (tmp_path / "r03_hasil.jsonl").write_text("".join(json.dumps(b) + "\n" for b in lama), encoding="utf-8")

    def kartu(i):
        return {"urut": i, "tanggal_teks": "2 minggu lalu", "teks": f"enak {i}", "rating_label": "5 bintang"}

    baru = {"status": "ok", "data": [kartu(i) for i in range(2)],
            "info": {"nama": "Solaria Grand Indonesia"}, "stat": {"berhenti": "batas_tahun"}}
    jalur = sm.tulis_hasil("r03", "Solaria Grand Indonesia", baru, aturan)
    isi = [json.loads(b) for b in jalur.read_text(encoding="utf-8").splitlines()]
    assert [b["teks"] for b in isi] == ["enak 0", "enak 1"]
    kode = [b["review_id"] for b in isi]
    assert len(set(kode)) == 2 and all(k.startswith("u") and len(k) == 17 for k in kode)
    assert all("penulis" not in b for b in isi)

    gagal = {"status": "tempat_tidak_cocok", "data": [], "info": {"nama": "Lain"}}
    sm.tulis_hasil("r03", "Solaria Grand Indonesia", gagal, aturan)
    assert len(jalur.read_text(encoding="utf-8").splitlines()) == 2
    meta = json.loads(jalur.with_suffix(".meta.json").read_text(encoding="utf-8"))
    assert meta["status"] == "tempat_tidak_cocok"


def _resolve():
    import sys
    sys.path.insert(0, str(ROOT / "scripts" / "scraping"))
    spec = importlib.util.spec_from_file_location(
        "resolve_tempat_uji", ROOT / "scripts" / "scraping" / "resolve_tempat.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def test_status_resolusi_ok_hanya_untuk_tempat_tunggal_yang_mirip() -> None:
    rt = _resolve()
    assert rt.status_resolusi(0.95, "https://www.google.com/maps/place/Bakmi+GM/data=x") == "OK"
    assert rt.status_resolusi(0.95, "https://www.google.com/maps/search/Bakmi%20GM") == "CEK"
    assert rt.status_resolusi(0.79, "https://www.google.com/maps/place/Leko/data=x") == "CEK"
    assert rt.status_resolusi(0.40, "https://www.google.com/maps/place/Lain/data=x") == "GAGAL"


def test_terapkan_hanya_baris_ok_tanpa_menimpa_url_manual(tmp_path: Path) -> None:
    import csv

    rt = _resolve()
    rt.CONFIG = tmp_path / "restaurants.csv"
    rt.CONFIG.write_text(
        "kode,nama,query,kota,kategori,target_ulasan,url,aktif\n"
        "r02,Bakmi GM Plaza Senayan,q,Jakarta,Mie,280,,1\n"
        "r03,Solaria Grand Indonesia,q,Jakarta,Keluarga,280,,1\n"
        "r07,Sushi Tei Plaza Senayan,q,Jakarta,Jepang,280,https://www.google.com/maps/place/manual,1\n",
        encoding="utf-8")
    baris = list(csv.DictReader(rt.CONFIG.open(encoding="utf-8")))
    keluaran = [
        {"kode": "r02", "status": "OK", "url": "https://www.google.com/maps/place/bakmi", "nama_maps": "Bakmi GM - Plaza Senayan"},
        {"kode": "r03", "status": "CEK", "url": "https://www.google.com/maps/place/leko", "nama_maps": "Leko Grand Indonesia"},
        {"kode": "r07", "status": "OK", "url": "https://www.google.com/maps/place/otomatis", "nama_maps": "Sushi Tei"},
    ]
    assert rt.terapkan(baris, keluaran) == 1
    hasil = {r["kode"]: r for r in csv.DictReader(rt.CONFIG.open(encoding="utf-8"))}
    assert list(hasil["r02"])[:8] == ["kode", "nama", "query", "kota", "kategori", "target_ulasan", "url", "nama_maps"]
    assert hasil["r02"]["url"].endswith("/bakmi") and hasil["r02"]["nama_maps"] == "Bakmi GM - Plaza Senayan"
    assert hasil["r03"]["url"] == "" and hasil["r03"]["nama_maps"] == ""
    assert hasil["r07"]["url"].endswith("/manual")              # verifikasi manual tidak ditimpa
    assert hasil["r07"]["aktif"] == "1"


@pytest.fixture
def situs():
    """Server HTTP lokal: path -> HTML; dipakai untuk halaman akun dan halaman tempat tiruan."""
    import http.server
    import threading

    halaman: dict[str, str] = {}

    class Penangan(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            isi = halaman.get(self.path.split("?")[0], "<html><body><h1>Hasil</h1></body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(isi.encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Penangan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield halaman, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


AKUN = "<html><body><h1>Pilih akun</h1><div>Lanjutkan ke Google Maps</div></body></html>"


def test_halaman_pilih_akun_dikenali_dan_menghentikan_restoran(browser, situs) -> None:
    halaman, dasar = situs
    halaman["/akun"] = AKUN
    halaman["/maps/place/x"] = ('<html><body><h1>Sushi Tei Plaza Senayan</h1>'
                                '<div role="tab">Ulasan</div></body></html>')
    sm = _modul()
    page = browser.new_page()
    page.goto(dasar + "/akun")
    assert sm.di_halaman_akun(page)
    page.goto(dasar + "/maps/place/x")
    assert not sm.di_halaman_akun(page)

    aturan = {"sampai_tahun": 2021, "maks_kartu": 3000, "max_scroll": 10}
    baris = {"kode": "r09", "nama": "HokBen Kelapa Gading", "query": "x", "url": dasar + "/akun"}
    hasil = sm.ambil_restoran(page, baris, aturan)
    page.close()
    assert hasil["status"] == "perlu_login" and hasil["data"] == []


def test_tautan_akun_google_bukan_hasil_tempat(browser, situs) -> None:
    """Saat sudah login, tombol akun berisi continue=.../maps/place/...; itu bukan hasil tempat."""
    halaman, dasar = situs
    halaman["/maps/place/x"] = (
        '<html><body><h1>Pempek Megaria</h1><div role="tab">Ulasan</div>'
        '<a href="https://accounts.google.com/SignOutOptions?continue='
        'https://www.google.com/maps/place/Pempek+Megaria">Akun</a></body></html>')
    sm = _modul()
    page = browser.new_page()
    page.goto(dasar + "/maps/place/x")
    status = page.evaluate(sm.JS_STATUS_HALAMAN)
    url = page.evaluate(sm.JS_URL_HASIL_PERTAMA)
    page.close()
    assert status["hasil"] == 0 and status["tab"] == 1
    assert url is None


def test_resolve_berhenti_di_halaman_akun_dan_menyimpan_catatan(browser, situs, tmp_path: Path) -> None:
    import csv

    halaman, dasar = situs
    halaman["/akun"] = AKUN
    rt = _resolve()
    page = browser.new_page()
    with pytest.raises(rt.HalamanAkun):
        rt._buka(page, dasar + "/akun")
    page.close()

    rt.HASIL = tmp_path / "resolusi_tempat.csv"
    rt.simpan_hasil([{"kode": "r04", "nama_config": "A", "status": "GAGAL", "catatan": "TimeoutError: x"}])
    rt.simpan_hasil([{"kode": "r09", "nama_config": "B", "status": "OK", "url": "u"}])
    isi = {r["kode"]: r for r in csv.DictReader(rt.HASIL.open(encoding="utf-8"))}
    assert set(isi) == {"r04", "r09"} and isi["r04"]["catatan"].startswith("TimeoutError")
