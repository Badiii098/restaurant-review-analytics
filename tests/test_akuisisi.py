"""Jembatan hasil scraping ke kontrak ulasan mentah dan rekap Tabel 3.1 (FR-01)."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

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

pytestmark = pytest.mark.kasus("U-09")

ROOT = Path(__file__).resolve().parents[1]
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


def _jalankan(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "scraping" / "siapkan_ulasan.py"),
                           "--root", str(root)], capture_output=True, text=True)


def test_skrip_tanpa_sampel_menulis_rekap_saja(tmp_path: Path) -> None:
    root = _proyek(tmp_path, sampel=False)
    proses = _jalankan(root)
    assert proses.returncode == 2, proses.stderr
    assert "kolom sampel" in proses.stderr
    assert (root / "reports" / "rekap_restoran.csv").exists()
    assert not (root / "data" / "raw" / "reviews.csv").exists()


def test_skrip_dengan_sampel_menulis_kontrak_dan_tabel(tmp_path: Path) -> None:
    root = _proyek(tmp_path, sampel=True)
    proses = _jalankan(root)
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
