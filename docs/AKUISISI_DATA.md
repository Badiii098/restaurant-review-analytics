# Akuisisi Data Ulasan Google Maps

Dokumen ini menjelaskan **rencana sampel** dan **cara mengambil data** ulasan publik
Google Maps untuk penelitian ABSA pada restoran. Skripnya:
`scripts/scraping/scrape_maps.py` (akuisisi), `scripts/scraping/siapkan_ulasan.py`
(penandaan, rekap, Tabel 3.1) dan `scripts/pilih_restoran.py` (pemeriksaan kriteria sampel).

---

## 1. Rencana sampel (mengacu Bab III)

| Butir | Ketetapan |
|---|---|
| Populasi | Ulasan publik berbahasa Indonesia pada restoran di Jabodetabek, terbit 2021–2026 |
| Kerangka sampel | 25 restoran kandidat berulasan banyak dengan kategori masakan beragam (`config/restaurants.csv`) |
| Teknik | **Purposive dua tahap** (proposal 3.1.3): 25 restoran kandidat ditelusuri, lalu ditetapkan **8 restoran** sampel yang (1) masih aktif dan terverifikasi di Google Maps, (2) memiliki minimal 300 ulasan di Google Maps, termasuk tanpa teks, dan (3) satu restoran per kategori. Jumlah ulasan tidak dipakai untuk mengurutkan. Periksa dengan `scripts/pilih_restoran.py` |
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

### 1.1 Sampel dikunci ke Tabel 3.1 proposal final (keputusan 22 Des 2026)

**Perubahan kriteria (25 Des 2026).** Rencana semula mengurutkan 18 kandidat menurut jumlah
ulasan berteks, maksimal dua per kategori. Aturan itu tidak dipakai lagi: setelah pengambilan
ulang, urutannya menghasilkan r08 dan r22, bukan r02 dan r07, dan sebagian kandidat tidak
terverifikasi di Google Maps. Delapan restoran dipertahankan karena semuanya aktif, memiliki
703–3.731 ulasan di Google Maps, dan berbeda kategori. Kolom `ulasan_maps` mencatat jumlah
ulasan di Google Maps saat pengambilan; `aktif=1` berarti tempatnya terverifikasi dan ulasannya
sudah diambil (10 restoran).

Sampel delapan restoran **tidak dipilih ulang** secara otomatis; kolom `sampel=1` pada
`config/restaurants.csv` ditetapkan sama dengan Tabel 3.1 proposal: r01, r02, r04, r07,
r09, r13, r17, r25.

**Pengganti r04, r17, r25 (22 Des 2026, disetujui pembimbing 1).** Tiga nama di Tabel 3.1
naskah awal (Restoran Sederhana Padang Fatmawati, Pempek Bung Cikini, Martabak Bangka
Kemang) tidak ditemukan di Google Maps dan tautan tempat yang dipakai Oktober 2026 tidak
tersimpan. Ketiganya diganti restoran yang memenuhi syarat awal yang sama (aktif, minimal
300 ulasan) dengan kota dan kategori yang sama: r04 → Restoran Sederhana (SA) Cipete
(Jakarta Selatan, Masakan Padang), r17 → Pempek Megaria (Jakarta Pusat, Masakan Palembang),
r25 → Martabak Kubang Hayuda, Jl. Dr. Saharjo (Jakarta Selatan, Martabak). Kandidat r25
pertama, Martabak Bandung Raya (Jl. RS Fatmawati), hanya menghasilkan 76 ulasan sah
2021–2026 sehingga diganti; datanya diarsipkan di `data/raw/maps/_arsip_r25_martabak_bandung_raya_20261222/`. Tabel 3.1,
Gambar 3.2–3.3, dan angka total ulasan di naskah direvisi mengikuti hasil scraping ulang. Jangan jalankan skrip lokal
`tahap1_ubah.py` dan `tahap2_sampel.py`: keduanya menimpa `config/restaurants.csv`.

- Data mentah Oktober 2026 (2.992 ulasan, data pendahuluan tahap pertama) tidak tersimpan
  lagi dan tidak dapat direproduksi persis karena isi Google Maps berubah. Sesuai proposal
  subbab 3.1.3, tahap kedua melengkapi setiap restoran sampai min(tersedia, 625) dan jumlah
  akhirnya dilaporkan pada Bab IV.
- r04, r17, r25 harus diverifikasi tempatnya (`url` dan `nama_maps`, bagian 4.1) lalu
  diambil ulang; `target_sampel` dibiarkan kosong sampai datanya ada.
- Hasil pengambilan cabang Ampera Raya (pengganti r04 sebelumnya) dipindahkan ke
  `data/raw/maps/_arsip_r04_ampera_raya_20261215/`, tidak dihapus. Data r08 dan r22
  tetap di `data/raw/maps/` tetapi bukan sampel.
- Bila tempat r17/r25 di Maps ternyata hanya memiliki sedikit ulasan, restoran tetap
  dianalisis dan kekurangannya dicatat sebagai batasan (proposal subbab 3.1.3).

## 2. Kriteria inklusi dan eksklusi

**Inklusi**
1. Ulasan yang tampil publik, teks berbahasa Indonesia.
2. Tanggal ulasan jatuh pada 1 Januari 2021 – 31 Desember 2026.
3. Syarat membahas minimal satu aspek **tidak** diterapkan pada tahap ini; ulasan tanpa
   aspek dicatat saat anotasi dan klasifikasi (proposal 3.1.3). Ulasan pendek
   seperti "enak banget" tetap sah; tidak ada batas panjang minimum.

**Eksklusi (ditandai, tidak dihapus)**
1. Ulasan tanpa teks / hanya rating bintang → `tanpa_teks`.
2. Teks hanya emoji/simbol → `hanya_simbol`.
3. Duplikat (`review_id` sama, atau restoran + rating + tanggal + teks ternormalisasi sama) → `duplikat`.
4. Ulasan di luar rentang tahun atau tanggal tak terbaca → `luar_rentang`.
5. Terjemahan otomatis Google (bukan teks asli berbahasa Indonesia) → `terjemahan_google`.
6. Balasan pemilik restoran yang terbaca sebagai ulasan → `balasan_pemilik`.
7. Teks bukan bahasa Indonesia → `bukan_indonesia`; campur kode tetap sah. Aturannya terbuka di
   `src/rra/io_layer/bahasa.py`.

**Pembersihan 25 Des 2026.** Scraper versi lama mengambil balasan pemilik bila pelanggan hanya
memberi bintang tanpa teks: 240 kartu pada r01 dan 72 pada r08. Balasan itu menyebut nama
pelanggan, jadi teksnya dikosongkan pada data mentah (`anonimkan_data_mentah.py`) dan kartunya
dihitung `tanpa_teks`. Scraper sudah diperbaiki. Bersama penyaringan bahasa, ulasan yang dipakai
menjadi **2.970** (sebelumnya 3.288).

**Batasan yang diketahui.** Data r13 hanya mencakup Desember 2024–Desember 2026 karena daftar
ulasannya macet sebelum habis. Sebagian ulasan yang berakhir dengan "…" terpotong saat diambil.

Ulasan yang dieksklusi **tetap tersimpan** di `data/processed/scraping/ulasan_bertanda.csv` agar jumlah sebelum dan
sesudah penyaringan dapat dilaporkan di Bab IV (bukan dihapus diam-diam).

## 3. Variabel yang direkam

| Kelompok | Kolom |
|---|---|
| Identitas tempat | `kode_restoran`, `nama_restoran_config`, `nama_tempat_maps`, `alamat`, `kota`, `kategori_config` |
| Identitas ulasan | `review_id` — kode acak (`u` + 16 heksadesimal) yang dibuat scraper, bukan ID Google |
| Polaritas | `rating`, `rating_label` |
| Waktu | `tanggal_teks`, `tanggal`, `tanggal_presisi` (`exact` / `relative` / `none`) |
| Isi | `teks` (asli, utuh setelah "Lainnya"), `teks_normal` (untuk deduplikasi), `terjemahan` (0/1) |
| Konteks | `sumber_url`, `diambil_pada` |

Sesuai proposal subbab 3.1.3, scraper **hanya membaca teks ulasan, rating bintang, dan
penanda tanggal** (ditambah penanda "Diterjemahkan oleh Google" untuk kriteria inklusi).
Nama penulis, foto profil, tautan profil, ID ulasan Google, balasan pemilik, jumlah suka, dan
penanda Local Guide tidak dibaca dan tidak disimpan. Data yang diambil sebelum aturan ini
dibersihkan dengan `scripts/scraping/anonimkan_data_mentah.py` (22 Des 2026).
| Tanda (`siapkan_ulasan.py`) | `tanpa_teks`, `hanya_simbol`, `duplikat`, `luar_rentang`, `terjemahan_google`, `balasan_pemilik`, `bukan_indonesia`, `sah`; `tanggal_di_batas` (perkiraan tanggal di batas rentang tahun, ditandai tanpa dikeluarkan) |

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
  **Tahap 1 purposive** dan dilaporkan.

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
yang perlu diulang.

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

# 3) pengambilan penuh restoran aktif, dicicil 3–4 restoran per kali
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
# rekap restoran aktif: tanda, tersedia, alasan berhenti
.venv/bin/python scripts/scraping/siapkan_ulasan.py

# periksa kriteria 8 restoran sampel (hanya membaca)
.venv/bin/python scripts/pilih_restoran.py

# Tabel 3.1 + data/raw/reviews.csv (625 ulasan sah terbaru per restoran)
.venv/bin/python scripts/scraping/siapkan_ulasan.py
```

Setelah itu lanjutkan alur README bagian 5.1: anotasi (docs/ANOTASI.md), `evaluate --iterasi 1`, lalu `run`.

## 7. Etika, kepatuhan, dan batasan

1. Hanya ulasan yang tampil **publik**. Peramban masuk memakai akun peneliti agar daftar
   ulasan publik terbuka seluruhnya; risikonya dinyatakan pada proposal 3.1.3. Data profil dan
   foto tidak diambil.
2. Jeda acak antar-gulir dan antar-restoran; tanpa paralelisasi agresif.
3. Untuk publikasi, lampirkan **contoh** ulasan (bukan seluruh korpus) dan simpan korpus
   secara lokal.
4. Ulasan dapat berisi bias pemilihan (hanya pengguna yang termotivasi menulis) dan
   ulasan palsu; hal ini dinyatakan sebagai batasan penelitian, bukan diabaikan.
5. Perubahan antarmuka Google Maps dapat menghentikan pengambilan; selector pada
   `scrape_maps.py` perlu diperbarui bila hal itu terjadi (lihat README, bagian 6).
