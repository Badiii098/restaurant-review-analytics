# Struktur data

| Direktori | Isi | Dikelola oleh |
|---|---|---|
| `raw/` | ulasan mentah: `reviews.csv` dengan kolom `review_id, text, rating, date, restaurant` | `scripts/import_reviews.py` (data nyata) atau `rra sample-data` (data contoh) |
| `raw/maps/` | hasil scraping `<kode>_hasil.jsonl` | `scripts/scraping/scrape_maps.py`; diubah ke `raw/reviews.csv` oleh `scripts/scraping/siapkan_ulasan.py` |
| `reference/` | data berlabel: `labels.csv`; berkas kerja anotasi `anotator_1.csv`, `anotator_2.csv`; `pertentangan.csv`; `gold_phrases.json` | anotasi manual + `scripts/merge_labels.py` |
| `reference/pilot/`, `reference/labels_pilot.csv` | label pilot iterasi 1 (±120 ulasan, satu anotator) | `make_annotation_template.py --pilot 120` + `merge_labels.py --pilot` |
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

| Tabel | Isi |
|---|---|
| `runs` | satu baris per jalan: komponen model, waktu tiap tahap, konfigurasi yang dipakai |
| `priorities` | peringkat prioritas beserta **volume, keparahan, keragaman, bobot** — bahan audit KR-2 |
| `predictions` | aspek, sentimen, dan tingkat keyakinan per ulasan |
| `restaurant_priorities` | peringkat lima aspek **per restoran** beserta volume, keparahan, keragaman |

Konfigurasi tiap jalan memuat `labels.sumber` (`pilot`/`final`) dan `labels.n_terpakai`;
API dan halaman `/hasil/restoran` memakainya untuk menandai angka dari label pilot.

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
