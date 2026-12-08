# Akuisisi Data Ulasan Google Maps

Dokumen ini menjelaskan **rencana sampel** dan **cara mengambil data** ulasan publik
Google Maps untuk penelitian ABSA pada restoran. Skripnya:
`scripts/scraping/scrape_maps.py` (akuisisi), `scripts/scraping/siapkan_ulasan.py`
(penandaan, rekap, Tabel 3.1) dan `scripts/pilih_restoran.py` (tahap 2 purposive).

---

## 1. Rencana sampel (mengacu Bab III)

| Butir | Ketetapan |
|---|---|
| Populasi | Ulasan publik berbahasa Indonesia pada restoran di Jabodetabek, terbit 2021–2026 |
| Kerangka sampel | 25 restoran kandidat berulasan banyak dengan kategori masakan beragam (`config/restaurants.csv`) |
| Teknik | **Purposive dua tahap**: dari 25 restoran kandidat, **18 restoran** lolos syarat awal; dari 18 itu dipilih **8 restoran** sampel dengan `scripts/pilih_restoran.py` (urut jumlah ulasan 2021–2026, maks. 2 per kategori, target = min(tersedia, 625)). Tujuh kandidat dikeluarkan pada tahap 1 (`aktif=0`): r06, r11, r14, r16, r18, r24, r20 |
| Target per restoran | **min(Tersedia, 625)**, persamaan (3.1); bila tersedia > 625 dipakai 625 ulasan sah **terbaru** |
| Urutan pengambilan | Urutkan **Terbaru** (*Newest*) agar periode 2021–2026 tercakup, bukan "Paling relevan" |
| Aturan berhenti | Sampai ulasan sebelum 2021 muncul atau daftar habis; batas pengaman 3.000 kartu (lihat bagian 4) |
| Bila tersedia < 625 | Seluruh ulasan sah dipakai; kekurangannya dicatat sebagai batasan |
| Unit analisis | Satu ulasan (bukan satu restoran); restoran menjadi stratum pelaporan |

**Rasional batas 625.** Batas atas mencegah satu restoran mendominasi data latih, sedangkan
restoran dengan ulasan lebih sedikit tetap dianalisis (BAB III). Pelatihan model memakai
gabungan delapan restoran sampel, bukan per restoran, sehingga kelas minoritas (negatif)
tetap terwakili; bobot kelas SVM `balanced`.

> Angka data lama (Oktober 2026: "6.874 ulasan", "7 restoran < 210") hilang bersama datanya
> dan tidak boleh dikutip. Angka baru diisi dari `reports/rekap_restoran.csv` dan
> `reports/tabel_3_1.md` setelah pengambilan ulang.

## 2. Kriteria inklusi dan eksklusi

**Inklusi**
1. Ulasan publik (dapat dibaca tanpa login), teks berbahasa Indonesia.
2. Tanggal ulasan jatuh pada 1 Januari 2021 – 31 Desember 2026.
3. Membahas minimal satu dari lima aspek layanan (dinilai saat anotasi). Ulasan pendek
   seperti "enak banget" tetap sah; tidak ada batas panjang minimum.

**Eksklusi (ditandai, tidak dihapus)**
1. Ulasan tanpa teks / hanya rating bintang → `tanpa_teks`.
2. Teks hanya emoji/simbol → `hanya_simbol`.
3. Duplikat (`review_id` sama, atau restoran + penulis + teks ternormalisasi sama) → `duplikat`.
4. Ulasan di luar rentang tahun atau tanggal tak terbaca → `luar_rentang`.
5. Terjemahan otomatis Google (bukan teks asli berbahasa Indonesia) → `terjemahan_google`.

Ulasan yang dieksklusi **tetap tersimpan** di `data/processed/scraping/ulasan_bertanda.csv` agar jumlah sebelum dan
sesudah penyaringan dapat dilaporkan di Bab IV (bukan dihapus diam-diam).

## 3. Variabel yang direkam

| Kelompok | Kolom |
|---|---|
| Identitas tempat | `kode_restoran`, `nama_restoran_config`, `nama_tempat_maps`, `alamat`, `kota`, `kategori_config` |
| Identitas ulasan | `review_id`, `penulis`, `local_guide`, `suka_teks` |
| Polaritas | `rating`, `rating_label` |
| Waktu | `tanggal_teks`, `tanggal`, `tanggal_presisi` (`exact` / `relative` / `none`) |
| Isi | `teks` (asli, utuh setelah "Lainnya"), `teks_normal` (untuk deduplikasi), `terjemahan` (0/1) |
| Konteks | `respons_pemilik`, `sumber_url`, `diambil_pada` |
| Tanda (`siapkan_ulasan.py`) | `tanpa_teks`, `hanya_simbol`, `duplikat`, `luar_rentang`, `terjemahan_google`, `sah` |

**Catatan presisi tanggal.** Google Maps menampilkan tanggal relatif ("2 tahun lalu").
Skrip menurunkan tanggal perkiraan dari hari pengambilan dan **menandainya** `relative`.
Untuk analisis tren per bulan, gunakan hanya baris `exact`; untuk klasifikasi sentimen,
seluruh baris dapat dipakai.

## 4. Prosedur pengambilan

### 4.1 Verifikasi identitas tempat (wajib sebelum scraping)

Pencarian berdasarkan nama bisa mendarat di tempat lain. Contohnya hasil resolusi
November: "Solaria Grand Indonesia" → "Leko Grand Indonesia", "Pempek Bung Cikini" →
"Pempek Bung Ama" (Depok). Karena itu scraper **hanya** mengambil restoran yang kolom
`url`-nya sudah diisi. Judul tempat di Maps juga dicocokkan dengan kolom `nama_maps`;
bila skornya < 0,80, ulasan tidak diambil.

```bash
# daftar kandidat aktif -> tempat terbaik di Maps (OK / CEK / GAGAL), nama resmi, alamat, total ulasan
.venv/bin/python scripts/scraping/resolve_tempat.py
# sematkan url + nama_maps untuk baris OK yang url-nya masih kosong
.venv/bin/python scripts/scraping/resolve_tempat.py --terapkan
```

Lalu periksa **setiap** baris dengan mata (nama + alamat), termasuk baris OK:

- **CEK/GAGAL:** buka Google Maps, cari restoran yang dimaksud, lalu salin URL
  `/maps/place/...` ke kolom `url` dan nama resminya ke kolom `nama_maps`.
- **Restoran tidak ada** (tutup, pindah, atau nama di daftar bukan tempat nyata): ubah
  `aktif=0`.
- Commit `config/restaurants.csv`. Perubahan nama cabang dan `aktif=0` adalah keputusan
  **Tahap 1 purposive** dan dilaporkan (jumlah kandidat yang lolos syarat awal bisa
  berubah dari 18).

### 4.2 Pengambilan ulasan

> **Penting — batas 10 ulasan untuk pengunjung anonim.** Sejak 2026 Google Maps
> hanya menampilkan 10 ulasan bila belum masuk, lalu memasang dinding login saat
> tombol "Lihat ulasan lainnya" diklik. Karena itu sesi scraping **wajib login
> sekali**; setelah itu sesi tersimpan di profil `.browser-profile/` dan dipakai
> ulang pada run berikutnya.

**Aturan berhenti (BAB III).** Ulasan diurutkan "Terbaru", lalu digulir sampai
20 ulasan beruntun bertanggal sebelum awal rentang (2021), atau sampai daftar
habis. Batas pengaman: 3.000 kartu per restoran (`sampling.pengaman_kartu`).
Semua kartu disimpan, **termasuk ulasan tanpa teks**, agar dapat ditandai, bukan
dihapus. Tombol "Lainnya" diklik agar teks panjang tidak terpotong, dan ulasan
"Diterjemahkan oleh Google" ditandai. Hasil disimpan berkala setiap 500 kartu.

Alasan berhenti tercatat pada `<kode>_hasil.meta.json` (kolom `berhenti`):

| `berhenti` | Arti | Tersedia di Tabel 3.1 |
|---|---|---|
| `batas_tahun` | ulasan sebelum 2021 sudah muncul | angka tepat |
| `habis` | daftar habis, sesuai total ulasan Google | angka tepat |
| `macet` | daftar berhenti memuat jauh di bawah total Google (< 90%) | `≥N` (batas bawah); ulangi restoran itu |
| `batas_pengaman` | 3.000 kartu tercapai | `≥N` (batas bawah), dilaporkan sebagai batasan |
| `habis_tanpa_total` | daftar habis tetapi total Google tak terbaca | `≥N`; ulangi restoran itu |
| `target` | mode `--pilot` saja | tidak dipakai untuk Tabel 3.1 |

Status tanpa ulasan:

| Status | Arti | Tindakan |
|---|---|---|
| `url_belum_diverifikasi` | kolom `url` kosong | jalankan bagian 4.1 |
| `tempat_tidak_cocok` | judul tempat di Maps tidak cocok dengan `nama_maps`/`nama` | periksa URL |
| `tab_ulasan_gagal`, `kosong`, `error:…` | halaman atau daftar ulasan tidak terbuka | ulangi dengan `--only` |
| `perlu_login` | sesi belum login, atau Google menampilkan "Pilih akun" alih-alih Maps; run berhenti agar restoran berikutnya tidak terbuang | `--login`, pilih akun sampai Maps terbuka, lalu ulangi restoran yang belum selesai |

Daftar yang macet di bawah 50 kartu dimuat ulang dan diulang sekali secara otomatis.
Run yang gagal (0 kartu) tidak menimpa hasil sebelumnya, dan ulasan dari tempat lain
tidak digabung.

Status `tidak_terurut` berarti urutan "Terbaru" gagal dipilih, sehingga aturan
tahun tidak sah. Ulangi restoran itu. `siapkan_ulasan.py` mencetak semua kandidat
yang perlu diulang, dan `pilih_restoran.py --tulis` menolak menetapkan sampel sampai
semua kandidat aktif berstatus `ok` atau `batas_pengaman`.

```bash
# 0) sekali saja: dependensi + browser Chromium untuk Playwright
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium

# 1) LOGIN SEKALI (jendela terbuka; login manual; skrip menunggu maks. 300 detik)
.venv/bin/python scripts/scraping/scrape_maps.py --login

# 1b) verifikasi tempat dan sematkan URL (bagian 4.1)
.venv/bin/python scripts/scraping/resolve_tempat.py --terapkan

# 2) uji kecil: selector, teks utuh, ulasan tanpa teks ikut tersimpan
.venv/bin/python scripts/scraping/scrape_maps.py --only r01 --maks-kartu 200

# 3) pengambilan penuh 18 kandidat aktif, dicicil 3–4 restoran per kali
.venv/bin/python scripts/scraping/scrape_maps.py --only r01,r02,r03,r04

# 3b) alternatif: menumpang Brave yang sudah login lewat port debug
#     brave-browser --remote-debugging-port=9222 --user-data-dir="$HOME/.config/brave-debug" &
.venv/bin/python scripts/scraping/scrape_maps.py --cdp http://127.0.0.1:9222 --only r01
```

Waktu perkiraan: 10–30 menit per restoran, tergantung jumlah ulasan sejak 2021 (sekitar 4–5 kartu per gulir, jeda acak 1,1–1,8 detik per gulir). Status `perlu_login` pada `*.meta.json` berarti sesi belum login.

> **Jangan jalankan `scripts/scraping/konsolidasi_data.py`.** Skrip lama itu
> memotong setiap restoran menjadi 400 ulasan dan memindahkan berkas ke arsip,
> sehingga angka Tersedia rusak. Cadangkan `data/raw/maps/` dan `logs/scraping/`
> ke penyimpanan luar setiap selesai satu cicilan, karena keduanya tidak masuk git.

## 5. Kendali mutu yang wajib dilaporkan

| Metrik | Sumber angka | Ambang |
|---|---|---|
| Alasan berhenti per kandidat | `data/raw/maps/*_hasil.meta.json`, kolom `berhenti` di rekap | `batas_tahun`/`habis`; `macet` diulang |
| Jumlah sebelum dan sesudah penyaringan | `reports/rekap_restoran.csv` (mentah, tanpa teks, simbol, duplikat, luar rentang, terjemahan) | dilaporkan apa adanya |
| Ulasan tersedia dan target per restoran | `reports/tabel_3_1.md` | target = min(tersedia, 625) |
| Cakupan tanggal presisi `exact` | kolom `tanggal_presisi` pada JSONL | dilaporkan; tanggal relatif dihitung dari hari pengambilan |
| Kesepakatan anotasi (Cohen's κ) | `scripts/compute_kappa.py` | ≥ 0,61 |

## 6. Menyambung ke pipeline ABSA

```bash
# rekap 18 kandidat: tanda, tersedia, alasan berhenti
.venv/bin/python scripts/scraping/siapkan_ulasan.py

# tahap 2 purposive: lihat dulu, lalu tetapkan 8 sampel (ditolak bila ada kandidat belum di-scrape)
.venv/bin/python scripts/pilih_restoran.py
.venv/bin/python scripts/pilih_restoran.py --tulis

# Tabel 3.1 + data/raw/reviews.csv (625 ulasan sah terbaru per restoran)
.venv/bin/python scripts/scraping/siapkan_ulasan.py
```

Setelah itu lanjutkan alur iterasi 1 (README bagian 5.1): label pilot, `evaluate --iterasi 1`, lalu `run`.

## 7. Etika, kepatuhan, dan batasan

1. Hanya ulasan **publik**; tidak menembus login, tidak mengambil data profil/foto.
2. Jeda acak antar-gulir dan antar-restoran; tanpa paralelisasi agresif.
3. Untuk publikasi, lampirkan **contoh** ulasan (bukan seluruh korpus) dan simpan korpus
   secara lokal.
4. Ulasan dapat berisi bias pemilihan (hanya pengguna yang termotivasi menulis) dan
   ulasan palsu; hal ini dinyatakan sebagai batasan penelitian, bukan diabaikan.
5. Perubahan antarmuka Google Maps dapat menghentikan pengambilan; selector pada
   `scrape_maps.py` perlu diperbarui bila hal itu terjadi (lihat README, bagian 6).
