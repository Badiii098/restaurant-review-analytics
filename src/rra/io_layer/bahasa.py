"""Penyaring isi ulasan: balasan pemilik restoran dan teks bukan bahasa Indonesia.

Proposal subbab 3.1.3 memakai ulasan pelanggan berbahasa Indonesia, termasuk campur
kode. Dua aturan di sini terbuka dan deterministik agar hasil penyaringan dapat
diperiksa satu per satu pada ``ulasan_bertanda.csv``.
"""

from __future__ import annotations

import re
import unicodedata

_BALASAN = re.compile(
    # "Dear Bapak/Ibu <nama>, ... terima kasih / mohon maaf ..."
    r"^\s*(?:dear|yth\.?|halo|hallo|hai|hi)\b[^.!?\n]{0,80}?"
    r"(?:bapak|ibu|kak|customer|pelanggan|sir|madam|mr|mrs|ms)\b.{0,160}?"
    r"(?:terima ?kasih|mohon maaf|thank you|apolog)"
    # "Terima kasih atas reviewnya, Bapak/Ibu <nama>"
    r"|(?:terima ?kasih|thank you) (?:atas|untuk|for) (?:the |your |kind )*"
    r"(?:review|ulasan|feedback|kunjungan|masukan|penilaian|rating)\w*[ ,]*(?:bapak|ibu|kak|bpk)"
    r"|bapak/ ?ibu (?:berkenan|untuk meneruskan)|kami tunggu (?:kedatangan|kunjungan)",
    re.IGNORECASE | re.DOTALL,
)

_INDONESIA = frozenset(
    """
    ada agak aja ajha aku anak antre antri asin atas atau bagus baik banget banyak bawah belum
    bersih bgt bisa bs buat buka buruk cepat cukup cuma dalam dan dari deh dekat dengan dgn di
    dimakan dingin disini dong emang enak enaknya enggak ga gak gk gurih hangat hanya harga
    harganya hari harus ini itu jadi jangan jauh jd jg jos joss juga kalau kali kalian kalo kami
    karena karyawan karyawannya kasih kasir ke kecewa kecil keluarga kesini kita klo kok kotor
    krn kurang lagi lama lambat langganan lebih legend legendaris lezat lg lokasi luar luas
    mahal makan makanan makanannya makasih manis mantab mantap masih mau memang menunya minum
    minuman mohon mungkin murah namun ngga nggak nih nikmat nya nyaman ok oke orang pada paling
    panas parah parkir parkiran pas pedas pelayan pelayanan pelayanannya pernah pesan pesanan
    petugas pokoknya porsi ramah ramai rame rasa rasanya recomended saat saja sama sampai sangat
    saya sedikit segar sekali selalu selama semoga sempit semua seperti sepi setiap sih sini sip
    situ suasana sudah suka tapi tdk teman tempat tempatnya terbaik terima terlalu ternyata
    tetap tetapi tetep tidak tolong top tp tutup udah untuk utk yang yg
    """.split()
)
_INGGRIS = frozenset(
    """
    a all always amazing ambience an and are as at atmosphere authentic awesome bad be been best
    breakfast but can cheap clean comfortable cozy delicious dinner dish dishes ever excellent
    expensive family fast food for friendly friends from good great had has have here i if in is
    it just like love loved lunch me more must my never nice no not of on one our perfect place
    price prices quality really recommended restaurant service slow so some staff taste tasty
    than that the their there they this time to try very wait waiting was we well were when
    which will with worth would you your
    """.split()
)
_AKHIRAN = re.compile(r"\w{3,}(?:nya|kan|lah)$")
_KATA = re.compile(r"[a-z]+")


def balasan_pemilik(teks: str | None) -> bool:
    """Benar bila teks adalah balasan pemilik restoran, bukan ulasan pelanggan."""
    return bool(_BALASAN.search(teks or ""))


def bukan_indonesia(teks: str | None) -> bool:
    """Benar bila teks jelas bukan bahasa Indonesia; campur kode tetap diterima.

    Ditandai bila lebih dari separuh hurufnya bukan huruf Latin, atau bila memuat
    minimal dua kata umum bahasa Inggris dan jumlahnya lebih dari dua kali kata
    umum bahasa Indonesia. Satu kata serapan seperti "recommended" tidak ditandai.
    """
    normal = unicodedata.normalize("NFKC", teks or "").lower()
    huruf = [c for c in normal if c.isalpha()]
    if huruf and sum(ord(c) > 0x24F for c in huruf) > len(huruf) / 2:
        return True
    kata = _KATA.findall(normal)
    inggris = sum(k in _INGGRIS for k in kata)
    indonesia = sum(k in _INDONESIA or bool(_AKHIRAN.match(k)) for k in kata)
    return inggris >= 2 and inggris > 2 * indonesia
