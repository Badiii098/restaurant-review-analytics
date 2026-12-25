"""Sumber daya bahasa Indonesia untuk praproses teks.

Kamus di sini sengaja diletakkan pada berkas terpisah agar dapat
diperbarui tanpa menyentuh logika praproses, dan agar setiap penambahan
kosakata dapat dicatat sebagai perubahan yang dapat ditelusuri.
"""

from __future__ import annotations

from collections.abc import Sequence

# --------------------------------------------------------------------------- #
# Kata umum yang tidak bermakna bagi klasifikasi aspek
# --------------------------------------------------------------------------- #
STOPWORDS: frozenset[str] = frozenset(
    """
    ada adalah adanya adapun agak agar akan akankah akhir akhiri akhirnya aku
    alias alih ampuh an anda antar antara antarpulau anya apabila apa apalagi
    apapun ara arah aras artinya asal asalkan atas atau ataupun awalnya awas
    bagaimana bagaimanakah bagaimanapun bagi bahkan bahwa bahwasanya
    bakal bakalan banyak beberapa begini beginian begitu belakang benar berada
    berakhir berakhirlah berapa berapakah berarti berasal berawal berbeda
    berharap berhenti berikan beritahu berjalan berkata berkehendak beberapa
    bila bilamana bilang bikin bisa bisakah boleh buat bukan bukankah bukanlah
    bung cara cukup dalam dan dapat dari daripada demi demikian dengannya
    dengan denganku dengannya dengn depan di dia dialah diam diantaranya dini
    dll dlu dosen dua dulu setelah oleh untuk pada ke dari yang se sebuah
    sebagai sebab karena itu ini tersebut yaitu ialah anda kamu saya kita kami
    mereka nya lah kah pun sih dong deh ya iya gitu gini juga saja aja masih
    hanya cuma kalau klo kalo udah sudah belum akan terus lalu kemudian serta
    atau maupun jadi maka kalau begitu sini situ sana mari ayo coba
    """.split()
)

# --------------------------------------------------------------------------- #
# Normalisasi kata tidak baku / singkatan
# --------------------------------------------------------------------------- #
SLANG_MAP: dict[str, str] = {
    # umum
    "yg": "yang", "dgn": "dengan", "utk": "untuk", "krn": "karena",
    "karna": "karena", "dr": "dari", "dlm": "dalam", "pake": "pakai",
    "pakai": "pakai", "jd": "jadi", "jg": "juga", "tp": "tapi",
    "tapi": "tetapi", "blm": "belum", "udh": "sudah", "udah": "sudah",
    "dah": "sudah", "gmna": "bagaimana", "gmn": "bagaimana",
    "gimana": "bagaimana", "emg": "memang", "memang": "memang",
    "bgt": "banget", "bgtt": "banget", "bngt": "banget", "sekali": "sangat",
    "bener": "benar", "bener2": "benar", "betul": "benar",
    "gak": "tidak", "ga": "tidak", "g": "tidak", "tdk": "tidak",
    "engga": "tidak", "enggak": "tidak", "nggak": "tidak", "ngga": "tidak",
    "kagak": "tidak", "gk": "tidak", "td": "tadi", "gpp": "tidak apa-apa",
    "maf": "maaf",  # hasil pemangkasan elongasi "maaaf"
    # kuliner
    "makanan": "makanan", "makannan": "makanan", "makanannya": "makanan",
    "masakannya": "makanan", "masakan": "makanan", "menu": "menu",
    "porsi": "porsi", "prsi": "porsi", "harga": "harga", "hrg": "harga",
    "harganya": "harga", "mahal": "mahal", "murce": "murah", "murah": "murah",
    "pelayanan": "pelayanan", "pelayanannya": "pelayanan",
    "pelayan": "pelayan", "plyn": "pelayanan", "service": "pelayanan",
    "tempat": "tempat", "tmpt": "tempat", "suasana": "suasana",
    "ruangan": "ruangan", "parkir": "parkir", "parkiran": "parkir",
    "toilet": "toilet", "wc": "toilet", "wifi": "wifi", "wi-fi": "wifi",
    # sifat
    "enak": "enak", "enakk": "enak", "mantap": "enak", "mantul": "enak",
    "lezat": "enak", "nikmat": "enak", "gurih": "enak", "hambar": "hambar",
    "asin": "asin", "basi": "basi", "keras": "keras", "lembek": "lembek",
    "lambat": "lambat", "lama": "lama", "lamaa": "lama", "lamaaa": "lama",
    "nunggu": "menunggu", "tunggu": "menunggu", "ngantri": "mengantre",
    "antri": "mengantre", "ramah": "ramah", "cuek": "cuek", "jutek": "cuek",
    "kotor": "kotor", "bersih": "bersih", "bau": "bau", "apek": "bau",
    "panas": "panas", "gerah": "panas", "berisik": "berisik",
    "ramai": "ramai", "nyaman": "nyaman", "sempit": "sempit",
    "rekomended": "direkomendasikan", "rekomen": "direkomendasikan",
    "worth": "sepadan", "sebanding": "sepadan",
}

# --------------------------------------------------------------------------- #
# Emoji -> kata (membawa muatan sentimen yang harus dipertahankan)
# --------------------------------------------------------------------------- #
EMOJI_MAP: dict[str, str] = {
    "😍": "senang", "🥰": "senang", "😋": "enak", "🤤": "enak",
    "👍": "bagus", "👌": "bagus", "🔥": "bagus", "⭐": "bagus",
    "🙏": "terima kasih", "😂": "lucu", "🤣": "lucu", "😊": "senang",
    "😐": "biasa", "🤔": "ragu", "😕": "kecewa", "🙁": "kecewa",
    "😞": "kecewa", "😢": "kecewa", "😡": "marah", "🤬": "marah",
    "👎": "buruk", "💩": "buruk", "🤢": "jijik", "🤮": "jijik",
    "😴": "lama", "⏰": "lama", "🐌": "lambat", "🥵": "panas",
    "🥶": "dingin", "💰": "mahal", "💸": "mahal", "💵": "murah",
    "🚗": "parkir", "🅿️": "parkir", "🚻": "toilet", "📶": "wifi",
}

# --------------------------------------------------------------------------- #
# Kata negasi dan penanda penegasan
# --------------------------------------------------------------------------- #
NEGATION_WORDS: frozenset[str] = frozenset(
    {"tidak", "bukan", "belum", "jangan", "tanpa", "kurang", "gagal", "nggak", "tak"}
)

INTENSIFIER_WORDS: frozenset[str] = frozenset(
    {"sangat", "banget", "amat", "terlalu", "sekali", "paling", "super", "begitu"}
)

# --------------------------------------------------------------------------- #
# Kata penghubung antarklausa
# --------------------------------------------------------------------------- #
# Dipakai untuk dua hal: (a) menghentikan cakupan negasi agar tidak melintasi
# batas klausa, dan (b) memecah ulasan menjadi klausa saat mengekstraksi frasa
# keluhan per aspek. Karena tanda baca dibuang pada tahap pembersihan, kata
# penghubung inilah satu-satunya penanda batas klausa yang tersisa.
# Daftarnya persis tujuh kata pada proposal subbab 2.4; jangan ditambah tanpa
# merevisi naskah.
CLAUSE_CONNECTORS: frozenset[str] = frozenset(
    {"dan", "tapi", "tetapi", "namun", "cuma", "serta", "sedangkan"}
)

# --------------------------------------------------------------------------- #
# Kata penanda aspek (proposal subbab 2.6; contoh dan aturannya di Lampiran 1)
# --------------------------------------------------------------------------- #
# Tabel L1.1 pada naskah hanya memuat contoh; daftar lengkapnya ada di sini.
#: Kata yang selalu menandai satu aspek.
ASPECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "makanan": (
        "makanan", "masakan", "hidangan", "sajian", "rasa", "porsi", "enak", "hambar",
        "asin", "basi", "nasi", "ayam", "sambal", "kuah", "menu", "gurih", "lezat",
        "pahit", "mentah", "lembek", "bumbu", "topping", "sayur", "daging",
    ),
    "pelayanan": (
        "pelayanan", "layanan", "pelayan", "petugas", "karyawan", "staf", "kasir",
        "menunggu", "ramah", "cuek", "pesanan", "salah pesan", "tanggap", "pesan",
        "dilayani", "kotak", "pesananku",
    ),
    "harga": (
        "harga", "mahal", "murah", "sepadan", "biaya", "bayar", "struk", "total",
        "tagihan", "tarif", "irit", "kemahalan", "nilai",
    ),
    "suasana": (
        "suasana", "tempat", "ruangan", "ruang", "nyaman", "gerah", "adem", "sejuk",
        "berisik", "ramai", "musik", "dekorasi", "pencahayaan", "ac", "pewangi",
    ),
    "fasilitas": (
        "fasilitas", "parkir", "parkiran", "toilet", "wifi", "musala", "mushola",
        "colokan", "charger", "kursi", "meja", "qris", "card", "sendok", "garpu",
        "tisu", "wastafel", "lift", "escalator",
    ),
}

#: Frasa yang dibaca utuh lebih dahulu, agar "tempat parkir" tidak ikut menandai
#: suasana lewat "tempat" dan "biaya layanan" tidak ikut menandai pelayanan.
FRASA_PENANDA: dict[str, str] = {
    "tempat parkir": "fasilitas", "tempat parkiran": "fasilitas",
    "tempat duduk": "fasilitas", "tempat ibadah": "fasilitas",
    "tempat salat": "fasilitas", "tempat sholat": "fasilitas",
    "bayar qris": "fasilitas", "biaya layanan": "harga",
}

#: Kata yang aspeknya bergantung pada benda yang dibicarakan di klausa yang sama
#: (Tabel L1.3): kata -> (aspek bawaan, aspek lain yang diperiksa berurutan).
#: "Meja kotor" menandai fasilitas, sedangkan "kotor" saja menandai suasana.
KATA_BERGANTUNG: dict[str, tuple[str, tuple[str, ...]]] = {
    "dingin": ("makanan", ("suasana",)),
    "keras": ("makanan", ("suasana",)),
    "panas": ("suasana", ("makanan",)),
    "bau": ("suasana", ("makanan", "fasilitas")),
    "aroma": ("suasana", ("makanan", "fasilitas")),
    **{kata: ("suasana", ("fasilitas", "makanan"))
       for kata in ("bersih", "kotor", "jorok", "kebersihan")},
    **{kata: ("suasana", ("fasilitas",)) for kata in ("sempit", "luas")},
    **{kata: ("pelayanan", ("fasilitas",))
       for kata in ("lama", "lambat", "cepat", "antre", "antrean", "antrian", "mengantre")},
}

#: Benda yang menentukan aspek pada ``KATA_BERGANTUNG``. Nama hidangan hanya dipakai
#: di sini, bukan sebagai penanda, karena aspek yang disebut sebagai bagian dari nama
#: menu atau tempat tidak dilabeli (Tabel L1.3).
BENDA_ASPEK: dict[str, tuple[str, ...]] = {
    "makanan": (
        "makanan", "masakan", "hidangan", "sajian", "menu", "nasi", "ayam", "bebek",
        "daging", "ikan", "udang", "sate", "satay", "bakmi", "mie", "sushi", "pempek", "martabak",
        "rendang", "gorengan", "sayur", "sambal", "kuah", "bumbu", "topping", "minyak",
        "minuman", "teh", "kopi", "air",
    ),
    "suasana": ("suasana", "tempat", "ruangan", "ruang", "ac", "musik", "suara", "area"),
    "fasilitas": (
        "parkir", "parkiran", "toilet", "wifi", "musala", "mushola", "colokan", "kursi",
        "meja", "sendok", "garpu", "piring", "gelas", "mangkok", "mangkuk", "tisu",
        "wastafel", "lift", "escalator",
    ),
}

# --------------------------------------------------------------------------- #
# Kata benda penanda aspek
# --------------------------------------------------------------------------- #
# Berbeda dari ASPECT_KEYWORDS, daftar ini **hanya** memuat kata yang menamai
# objek atau bagian layanan, bukan kata sifat penilainya. Pembedaan ini penting:
# ASPECT_KEYWORDS memuat kata seperti "hambar", "mahal", "lambat", dan "kotor"
# yang justru merupakan kata keluhan paling informatif. Bila kata-kata itu ikut
# dibuang sebagai "penanda aspek", daftar frasa keluhan kehilangan justru isi
# yang paling berguna bagi pengelola restoran.
#
# Dipakai untuk menyaring frasa satu kata yang tidak informatif — frasa
# "harga" pada aspek harga hanya mengulang nama aspeknya sendiri.
ASPECT_NOUNS: tuple[str, ...] = (
    # makanan
    "makanan", "masakan", "menu", "nasi", "ayam", "sambal", "kuah", "bumbu",
    "topping", "sayur", "daging", "rasa", "porsi", "hidangan", "sajian",
    # pelayanan
    "pelayanan", "layanan", "pelayan", "petugas", "kasir", "pesanan", "pesan", "antre", "antrian",
    "kotak", "staf", "karyawan",
    # harga
    "harga", "biaya", "tagihan", "struk", "total", "bayar", "nilai", "tarif",
    # suasana
    "suasana", "tempat", "ruangan", "ruang", "kursi", "meja", "musik",
    "dekorasi", "pencahayaan", "ac", "pewangi",
    # fasilitas
    "fasilitas", "parkir", "parkiran", "toilet", "wifi", "musala", "mushola",
    "colokan", "charger", "sendok", "tisu", "lift", "escalator",
)


#: Akhiran yang boleh mengikuti kata penanda aspek pada pencocokan klausa.
AKHIRAN_DIIZINKAN: frozenset[str] = frozenset({"nya", "ku", "mu", "lah", "kah"})


def _kata_cocok(token: str, kunci: str) -> bool:
    """Benar bila token adalah kata penanda, dengan atau tanpa akhiran dan negasi.

    Praproses menempelkan negasi pada kata sesudahnya ("kurang_ramah"), sehingga
    bagian setelah garis bawah ikut diperiksa.
    """
    return any(bentuk == kunci
               or (bentuk.startswith(kunci) and bentuk[len(kunci):] in AKHIRAN_DIIZINKAN)
               for bentuk in {token, token.rsplit("_", 1)[-1]})


def klausa_cocok(klausa: str, kata_kunci: Sequence[str]) -> bool:
    """Benar bila klausa memuat salah satu kata pada ``kata_kunci``.

    Pencocokan dilakukan **per kata**, bukan per substring pada seluruh
    klausa: kata penanda ``menu`` tidak boleh cocok dengan ``menunggu``.
    Akhiran pemilik/keterangan (``-nya``, ``-ku``, ``-mu``, ``-lah``, ``-kah``)
    tetap diizinkan, sehingga ``tempatnya`` dikenali sebagai ``tempat``.
    Kata kunci berupa frasa (memuat spasi) dicocokkan sebagai frasa utuh.
    """
    if not kata_kunci:
        return True
    tokens = klausa.split()
    return any(
        f" {kunci} " in f" {klausa} " if " " in kunci
        else any(_kata_cocok(token, kunci) for token in tokens)
        for kunci in kata_kunci)


def aspek_klausa(klausa: str) -> set[str]:
    """Aspek yang ditandai satu klausa bersih menurut panduan anotasi (Lampiran 1).

    Urutannya: frasa utuh, kata yang selalu menandai satu aspek, lalu kata yang
    aspeknya bergantung pada benda di klausa yang sama. Satu klausa dapat
    menandai lebih dari satu aspek atau tidak menandai aspek apa pun.
    """
    aspek: set[str] = set()
    sisa = klausa.split()
    for frasa, tujuan in FRASA_PENANDA.items():
        depan, belakang = frasa.split()
        for i in range(len(sisa) - 1):
            if sisa[i] == depan and _kata_cocok(sisa[i + 1], belakang):
                aspek.add(tujuan)
                sisa[i] = sisa[i + 1] = ""
    teks_sisa = " ".join(t for t in sisa if t)
    aspek |= {a for a, kunci in ASPECT_KEYWORDS.items() if klausa_cocok(teks_sisa, kunci)}
    for kata, (bawaan, lain) in KATA_BERGANTUNG.items():
        if klausa_cocok(teks_sisa, (kata,)):
            aspek.add(next((a for a in lain if klausa_cocok(klausa, BENDA_ASPEK[a])), bawaan))
    return aspek


def teks_aspek(klausa: Sequence[str], aspek: str, cadangan: str) -> tuple[str, bool]:
    """Masukan sentimen aspek: gabungan klausa yang memuat penanda aspek (subbab 2.6).

    Mengembalikan ``(teks, fallback)``. Bila tidak ada klausa yang memuat
    penanda aspek (misalnya aspek dibahas tersirat), ``cadangan`` — seluruh
    ulasan — dipakai dan ``fallback`` bernilai ``True``.
    """
    dipilih = [k for k in klausa if k and aspek in aspek_klausa(k)]
    if dipilih:
        return " ".join(dipilih), False
    return cadangan, True
