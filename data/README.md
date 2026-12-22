# Struktur data

| Direktori | Isi | Dikelola oleh |
|---|---|---|
| `raw/` | ulasan mentah: `reviews.csv` dengan kolom `review_id, text, rating, date, restaurant` | `scripts/import_reviews.py` (data nyata) atau `rra sample-data` (data contoh) |
| `raw/maps/` | hasil scraping `<kode>_hasil.jsonl` | `scripts/scraping/scrape_maps.py`; diubah ke `raw/reviews.csv` oleh `scripts/scraping/siapkan_ulasan.py` |
| `reference/` | data berlabel: `labels.csv`; berkas kerja anotasi `anotator_1.csv` (500, kolom `pilot`), `anotator_2.csv` (100), `tambahan_purposive.csv` (bila perlu); `pertentangan.csv`; `gold_phrases.json` | anotasi manual + `scripts/make_annotation_template.py`, `scripts/pilot_sebaran.py`, `scripts/merge_labels.py` |
| `processed/` | `rra.sqlite` — hasil tiap jalan beserta komponen skor prioritas | `python -m rra.cli run` |

## Format `raw/reviews.csv`

| Kolom | Wajib | Keterangan |
|---|---|---|
| `review_id` | ya | identitas unik ulasan; untuk Google Maps gunakan awalan `GM` + sidik jari isi teks |
| `text` | ya | teks ulasan **apa adanya**, jangan diperbaiki ejaannya |
| `rating` | sebaiknya | bintang 1–5; dipakai menghitung keparahan. Bila kosong, keparahan memakai nilai bawaan 0,5 |
| `date` | tidak | tanggal ulasan (ISO `YYYY-MM-DD`) |
| `restaurant` | tidak | nama restoran seperti kolom `nama` di `config/restaurants.csv` (sama dengan kolom `restoran` berkas urutan pakar); dasar peringkat per restoran |

## Format `reference/labels.csv`

| Kolom | Isi |
|---|---|
| `review_id` | harus ada pada `raw/reviews.csv` |
| `text` | salinan teks ulasan (mempermudah pemeriksaan) |
| `aspect` | `makanan`, `pelayanan`, `harga`, `suasana`, atau `fasilitas` |
| `sentiment` | `positif`, `negatif`, atau `netral` |

Satu ulasan boleh muncul beberapa kali — satu baris per aspek. Tata cara
pelabelan ada di `docs/ANOTASI.md`.

## Isi basis data `processed/rra.sqlite`

Enam tabel sesuai ERD proposal Gambar 3.8:

| Tabel | Isi |
|---|---|
| `runs` | satu baris per jalan: komponen model, waktu tiap tahap, bobot dan konfigurasi yang dipakai |
| `priorities` | peringkat lima aspek beserta **volume, keparahan, keragaman** — gabungan (`restaurant = ''`) dan **per restoran** (`restaurant` = nama restoran) |
| `phrases` | frasa keluhan dominan per aspek |
| `recommendations` | rekomendasi tindakan per frasa pemicu |
| `predictions` | aspek, sentimen, dan tingkat keyakinan per ulasan |
| `review_severity` | keparahan per ulasan dari rating bintang |

Konfigurasi tiap jalan memuat `labels.sumber` (`final`) dan `labels.n_terpakai`, sehingga
setiap angka pada API dan halaman `/hasil/restoran` dapat ditelusuri ke data latihnya.

Konfigurasi disimpan bersama setiap hasil, sehingga suatu angka dapat
direproduksi persis walau nilai bawaannya kemudian diubah.

## Catatan mengenai data mentah

Ulasan yang dikumpulkan berisi tulisan orang lain. Sebelum dipublikasikan:

- jangan menampilkan nama penulis ulasan;
- ringkas atau buramkan rincian yang dapat menunjuk seseorang;
- cantumkan sumber data dan tanggal pengambilan pada naskah skripsi;
- patuhi Syarat Layanan penyedia data — pengambilan otomatis dari Google Maps
  perlu diperhatikan ketentuannya, dan cara paling aman adalah ekspor resmi
  atau penyalinan manual dengan pencantuman sumber.
