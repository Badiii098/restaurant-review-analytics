"""Pengujian Lapisan 2 — praproses teks."""

from __future__ import annotations

import pytest

from rra.preprocess.cleaner import TextCleaner, ngrams
from rra.preprocess.resources import CLAUSE_CONNECTORS, aspek_klausa, klausa_cocok, teks_aspek

pytestmark = pytest.mark.kasus("U-02")


@pytest.fixture()
def cleaner() -> TextCleaner:
    return TextCleaner()


def test_lowercase_and_punctuation_removed(cleaner: TextCleaner) -> None:
    result = cleaner.clean("Makanannya ENAK banget!!!")
    assert result == result.lower()
    assert "!" not in result


def test_elongation_collapsed(cleaner: TextCleaner) -> None:
    assert "enak" in cleaner.clean("enakkkkk banget")


def test_slang_normalised(cleaner: TextCleaner) -> None:
    assert "tidak" in cleaner.clean("gak enak")


def test_negation_marks_following_word(cleaner: TextCleaner) -> None:
    result = cleaner.clean("makanannya tidak enak")
    assert "tidak_enak" in result


def test_negation_window_stops_at_clause_connector(cleaner: TextCleaner) -> None:
    """Negasi tidak boleh menyeberang ke klausa berikutnya.

    Tanpa aturan ini, kata "bumbunya" ikut ditandai ternyata oleh "kurang",
    padahal keduanya membahas hal yang berbeda.
    """
    result = cleaner.clean("rasanya kurang tapi bumbunya meresap")
    assert "bumbunya" in result
    assert "tidak_bumbunya" not in result


def test_negation_does_not_chain_across_words(cleaner: TextCleaner) -> None:
    """Negasi hanya menandai satu kata, bukan seluruh kata sesudahnya.

    Sebelum perbaikan, "tidak datang parkirnya juga susah" menghasilkan
    "tidak_datang", "tidak_parkirnya", dan "tidak_juga" sekaligus. Penanda
    semacam "tidak_juga" tidak ada dalam bahasa Indonesia dan mengotori
    fitur yang dipelajari model.
    """
    result = cleaner.clean("tidak datang parkirnya juga susah")
    assert "tidak_datang" in result
    assert "tidak_juga" not in result
    assert "tidak_parkirnya" not in result


def test_clause_split_on_punctuation_and_connectors(cleaner: TextCleaner) -> None:
    clauses = cleaner.clauses("Makanannya hambar. Pelayanannya ramah, tapi toiletnya kotor")
    assert len(clauses) >= 3
    assert any("hambar" in clause for clause in clauses)
    assert any("toiletnya kotor" in clause for clause in clauses)


def test_clean_clauses_are_individually_cleaned(cleaner: TextCleaner) -> None:
    clauses = cleaner.clean_clauses("Makanannya tidak enak, tempatnya nyaman")
    assert any("tidak_enak" in clause for clause in clauses)
    assert all(clause == clause.lower() for clause in clauses)


def test_penghubung_klausa_sama_dengan_proposal() -> None:
    """Proposal subbab 2.4 menyebut tepat tujuh kata penghubung antarklausa."""
    assert {"dan", "tapi", "tetapi", "namun", "cuma", "serta", "sedangkan"} == CLAUSE_CONNECTORS


@pytest.mark.parametrize(("mentah", "token"), [
    ("tidak enak", "tidak_enak"), ("kurang enak", "kurang_enak"),
    ("belum datang", "belum_datang"), ("tanpa sambal", "tanpa_sambal"),
])
def test_penanda_negasi_ditempel_apa_adanya(cleaner: TextCleaner, mentah: str, token: str) -> None:
    """Proposal subbab 2.4: penanda negasi ditempelkan apa adanya pada kata terdekat."""
    assert token in cleaner.clean(mentah).split()


def test_angka_dihapus_bersama_url_mention_sebelum_emoji(cleaner: TextCleaner) -> None:
    """Proposal subbab 2.4: URL, mention, tagar, dan angka dihapus sebelum konversi emoji."""
    tahap = cleaner.trace("nunggu 30 menit @kasir http://x.id #kecewa")
    urutan = list(tahap)
    assert urutan.index("03b_angka") < urutan.index("04_emoji")
    assert "30" not in tahap["03b_angka"].split()


def test_clause_connectors_are_removed_from_clean_text(cleaner: TextCleaner) -> None:
    result = cleaner.clean("makanan enak dan harga murah")
    for connector in CLAUSE_CONNECTORS:
        assert connector not in result.split()


def test_trace_covers_all_stages(cleaner: TextCleaner) -> None:
    stages = cleaner.trace("Makannya gak enak bgt 🙏")
    assert set(stages) >= {"00_mentah", "01_lowercase", "07_tanda_baca", "08_negasi", "10_final"}
    assert stages["00_mentah"] != stages["10_final"]


def test_ngrams_respects_length() -> None:
    assert ngrams(["a", "b", "c"], 2) == [("a", "b"), ("b", "c")]
    assert ngrams(["a"], 2) == []
    assert ngrams(["a", "b"], 0) == []


def test_empty_input_is_safe(cleaner: TextCleaner) -> None:
    assert cleaner.clean("") == ""
    assert cleaner.clauses("") == []
    assert cleaner.clean_clauses("") == []


# --- Bentuk ulasan Google Maps asli (iterasi 1) -------------------------------


@pytest.mark.parametrize(("mentah", "baku"), [
    ("enakkkkk", "enak"), ("mantappp", "enak"),  # SLANG_MAP: mantap -> enak ("bangettt", "banget"),
    ("ramaaah", "ramah"), ("lamaaa", "lama"),
])
def test_elongasi_kembali_ke_kata_baku(cleaner: TextCleaner, mentah: str, baku: str) -> None:
    assert cleaner.clean(f"pelayan {mentah}").split()[-1] == baku


def test_tanda_baca_berulang_dibuang(cleaner: TextCleaner) -> None:
    assert cleaner.clean("Enak!!!!! Mantap???") == "enak enak"


def test_baris_baru_memisahkan_klausa(cleaner: TextCleaner) -> None:
    klausa = cleaner.clean_clauses("Makanannya enak\nTapi pelayanannya lama banget")
    assert klausa == ["makanan enak", "pelayanan lama banget"]


def test_singkatan_penghubung_memecah_klausa(cleaner: TextCleaner) -> None:
    klausa = cleaner.clean_clauses("gk enak bgt tp murah")
    assert klausa == ["tidak_enak banget", "murah"]


@pytest.mark.parametrize("penghubung", sorted(CLAUSE_CONNECTORS))
def test_setiap_penghubung_dibuang_dari_teks_bersih(cleaner: TextCleaner, penghubung: str) -> None:
    assert penghubung not in cleaner.clean(f"makanan enak {penghubung} harga murah").split()


def test_slang_bertanda_baca_tetap_dinormalisasi(cleaner: TextCleaner) -> None:
    assert cleaner.clean("enak bgt, gk mahal") == "enak banget tidak_mahal"


def test_ulasan_emoji_saja_tetap_bermakna(cleaner: TextCleaner) -> None:
    assert cleaner.clean("😍😍") != ""


def test_negasi_tidak_melintasi_koma(cleaner: TextCleaner) -> None:
    assert cleaner.clean_clauses("Tempatnya tidak bersih, makanannya enak") == [
        "tempatnya tidak_bersih", "makanan enak"]


def test_klausa_cocok_per_kata_dengan_akhiran() -> None:
    assert klausa_cocok("parkirnya susah", ("parkir",))
    assert not klausa_cocok("menunggu lama", ("menu",))


def test_teks_aspek_hanya_klausa_aspek() -> None:
    assert teks_aspek(["makanannya enak", "parkirnya susah"], "fasilitas", "x") == ("parkirnya susah", False)


def test_teks_aspek_menggabungkan_beberapa_klausa() -> None:
    hasil, cadangan = teks_aspek(["toilet kotor", "rasa enak", "parkir sempit"], "fasilitas", "x")
    assert hasil == "toilet kotor parkir sempit" and cadangan is False


def test_teks_aspek_fallback_ke_seluruh_ulasan() -> None:
    assert teks_aspek(["suka sekali"], "harga", "seluruh ulasan") == ("seluruh ulasan", True)
    assert teks_aspek([], "harga", "seluruh ulasan") == ("seluruh ulasan", True)


def test_pujian_dan_keluhan_dengan_kata_baik_tidak_hilang(cleaner: TextCleaner) -> None:
    assert cleaner.clean("pelayanan baik") == "pelayanan baik"
    assert cleaner.clean("pelayanan tidak baik") == "pelayanan tidak_baik"


def test_td_berarti_tadi_bukan_negasi(cleaner: TextCleaner) -> None:
    assert "tidak" not in cleaner.clean("td makan di sini enak")


def test_terima_kasih_bukan_aspek_pelayanan_dan_antri_termasuk(cleaner: TextCleaner) -> None:
    assert "pelayanan" not in aspek_klausa(cleaner.clean("terima kasih 🙏"))
    assert "pelayanan" in aspek_klausa(cleaner.clean("antri lama"))


# --------------------------------------------------------------------------- #
# Perilaku yang dijanjikan naskah proposal
# --------------------------------------------------------------------------- #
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
