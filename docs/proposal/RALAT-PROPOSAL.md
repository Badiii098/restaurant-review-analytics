# Ralat proposal final: penggantian tiga restoran sampel

Acuan: `1.PROPOSAL/FINAL/[Proposal] _Abdi-Arya-Pratama_2310511145.pdf`.
Dasar: verifikasi 22 Desember 2026 menemukan r04, r17, dan r25 pada Tabel 3.1 tidak ada
di Google Maps, dan tautan tempat Oktober 2026 tidak tersimpan. Pembimbing 1 menyetujui
perbaikan ("silahkan perbaiki").

**Yang tidak berubah:** judul, rumusan masalah, tujuan, metode, rumus prioritas, hipotesis,
KNF, arsitektur, delapan restoran, sebaran kota (Jakarta Pusat 4, Jakarta Selatan 2,
Jakarta Utara 1, Bekasi 1), kategori, batas 625, dan 500 label. Kriteria pemilihan sampel
berubah pada 25 Desember 2026, lihat bagian 10.

**Sumber angka:** `data/raw/reviews.csv` dan `reports/tabel_3_1.md` (keluaran
`scripts/scraping/siapkan_ulasan.py`). Gambar pengganti ada di `docs/proposal/gambar/`
(dibuat ulang dengan `python scripts/proposal/gambar_ralat.py`).

| Restoran lama (Tabel 3.1) | Pengganti | Kota, kategori | Ulasan di Maps |
|---|---|---|---|
| r04 Restoran Sederhana Padang Fatmawati | Restoran Sederhana (SA) Cipete | Jakarta Selatan, Masakan Padang | 1.183 |
| r17 Pempek Bung Cikini | Pempek Megaria | Jakarta Pusat, Masakan Palembang | 1.296 |
| r25 Martabak Bangka Kemang | Martabak Kubang Hayuda | Jakarta Selatan, Martabak | 2.891 |

---

## 1. Halaman 1, §1.1 Latar Belakang

**Lama:** Dari 2.992 ulasan pada 8 restoran sampel yang diambil pada Oktober 2026, 69,4%
bertanda bintang lima, sehingga rata-rata bintang tampak sangat baik. Namun 385 ulasan
(12,9%) bertanda bintang satu atau dua, …

**Baru:** Dari 3.288 ulasan pada 8 restoran sampel yang diambil pada Desember 2026, 70,1%
bertanda bintang lima, sehingga rata-rata bintang tampak sangat baik. Namun 407 ulasan
(12,4%) bertanda bintang satu atau dua, …

## 2. Halaman 3, §1.3 Batasan Masalah butir 2

**Lama:** … min(tersedia, 625); data pendahuluan tahap pertama (Oktober 2026) berjumlah
2.992 ulasan, dan jumlah akhir setelah pengambilan tahap kedua dilaporkan pada Bab IV.

**Baru:** … min(tersedia, 625); hasil pengambilan Desember 2026 berjumlah 3.288 ulasan,
dan jumlah akhir yang dianalisis setelah penyaringan dilaporkan pada Bab IV.

## 3. Halaman 22, §3.1.3 (akhir paragraf kriteria tahap kedua)

**Lama:** Pemilihan dijalankan oleh fungsi deterministik pada prototipe sehingga hasilnya
dapat diulang.

**Baru:** Hasil pemilihan dicatat pada berkas konfigurasi prototipe
(config/restaurants.csv) sehingga dapat diulang. Pada verifikasi Desember 2026, tiga
restoran hasil tahap pertama (r04, r17, dan r25) tidak ditemukan di Google Maps, sehingga
diganti dengan restoran berkota dan berkategori sama yang memenuhi syarat awal; penggantian
ini disetujui pembimbing.

## 4. Halaman 23, §3.1.3 (setelah persamaan 3.1)

**Lama:** Pengambilan tahap pertama pada Oktober 2026 dibatasi 400 ulasan terbaru per
restoran, sehingga lima restoran (r01, r04, r07, r17, dan r25) mencapai batas tersebut,
sedangkan tiga restoran lainnya berhenti pada 305–346 ulasan. Pengambilan tahap kedua pada
Desember 2026–Januari 2027 melengkapi setiap restoran sampai target persamaan (3.1); jumlah
akhirnya dilaporkan pada Bab IV.

**Baru:** Pengambilan tahap kedua pada Desember 2026 melengkapi setiap restoran sampai
target persamaan (3.1): r01 dan r13 mencapai batas 625 ulasan, sedangkan enam restoran
lainnya memakai seluruh ulasan yang tersedia (187–532 ulasan), sehingga terkumpul 3.288
ulasan (Tabel 3.1).

## 5. Halaman 24, Tabel 3.1 (judul tetap)

Ganti kolom terakhir menjadi **Ulasan Terkumpul (Des 2026)**, lalu isi:

| Kode | Restoran | Kota | Kategori | Ulasan Terkumpul (Des 2026) |
|---|---|---|---|---|
| r01 | Sate Khas Senayan Kebon Sirih | Jakarta Pusat | Restoran keluarga | 625 |
| r02 | Bakmi GM Plaza Senayan | Jakarta Pusat | Mie dan bakmi | 187 |
| r04 | Restoran Sederhana (SA) Cipete | Jakarta Selatan | Masakan Padang | 233 |
| r07 | Sushi Tei Plaza Senayan | Jakarta Pusat | Masakan Jepang | 221 |
| r09 | HokBen Kelapa Gading | Jakarta Utara | Cepat saji Jepang | 532 |
| r13 | Bebek Kaleyo Bekasi | Bekasi | Masakan Sunda | 625 |
| r17 | Pempek Megaria | Jakarta Pusat | Masakan Palembang | 444 |
| r25 | Martabak Kubang Hayuda | Jakarta Selatan | Martabak | 421 |
| | **Jumlah 8 restoran** | | | **3.288** |

**Sumber lama:** Hasil pengumpulan data tahap pertama, Oktober 2026 (config/restaurants.csv)
**Sumber baru:** Hasil pengumpulan data tahap kedua, 22 Desember 2026 (config/restaurants.csv)

## 6. Halaman 24, Gambar 3.2 dan Gambar 3.3 (judul tetap)

Ganti gambarnya dengan:
- `docs/proposal/gambar/Gambar 3.2 - Ulasan terkumpul per restoran sampel.png`
- `docs/proposal/gambar/Gambar 3.3 - Sebaran restoran sampel per kota.png`
  (Jakarta Pusat 4 restoran / 1.477 ulasan, Jakarta Selatan 2 / 654, Jakarta Utara 1 / 532,
  Bekasi 1 / 625)

## 7. Halaman 30, Gambar 3.10 (judul tetap)

Kotak "Uji kesesuaian pakar (ρ Spearman, **Wilcoxon**)" menjadi
"Uji kesesuaian pakar (ρ Spearman, **uji tanda**)", sesuai §2 dan §3 yang menyatakan
Wilcoxon tidak dipakai. Gambar pengganti:
`docs/proposal/gambar/Gambar 3.10 - Komponen skor prioritas aspek.png`

## 8. Halaman 37, Tabel 3.6 Alat penelitian, baris pytest-cov dan mutmut

**Lama:** ≥ 5.0, ≥ 3.0
**Baru:** ≥ 5.0, ≥ 3.2

Alasan: sumber Tabel 3.6 adalah requirements.txt, yang menulis `mutmut>=3.2`; konfigurasi
mutmut di pyproject.toml memakai opsi versi 3.x yang lebih baru.

## 9. Halaman 38, Tabel 3.7 Bahan penelitian, baris "Ulasan terkumpul"

**Lama:** 2.992 ulasan (tahap pertama) · Ulasan berteks dari 8 restoran sampel, diambil
Oktober 2026; tahap kedua melengkapi sampai min(tersedia, 625) per restoran dan jumlah
akhirnya dilaporkan pada Bab IV; …

**Baru:** 3.288 ulasan · Ulasan berteks dari 8 restoran sampel, diambil Desember 2026
sampai min(tersedia, 625) per restoran; jumlah akhir yang dianalisis dilaporkan pada
Bab IV; …

**Sumber lama:** Hasil pengumpulan data tahap pertama (Oktober 2026) dan rencana penelitian
**Sumber baru:** Hasil pengumpulan data tahap kedua (Desember 2026) dan rencana penelitian

---

## 10. Tambahan 25 Desember 2026

Bagian 1–9 dan tambahan ini sudah diterapkan pada `1.PROPOSAL/DRAF/[DRAF] Proposal - Abdi Arya
Pratama .docx`. Bila teks di atas berbeda dengan naskah, naskah yang berlaku.

- **Kriteria sampel** (§1.3 butir 1, §2.3, §3.1.3, Tabel 3.7): dari 25 kandidat yang ditelusuri
  ditetapkan 8 restoran yang masih aktif dan terverifikasi, memiliki minimal 300 ulasan di Google
  Maps, dan satu restoran per kategori. "18 kandidat" dan pengurutan menurut jumlah ulasan dihapus,
  dan alasan perubahannya ditulis di §3.1.3.
- **Data Oktober** (§3.1.3): dinyatakan tidak dipakai karena berkas mentah dan tautannya tidak
  tersimpan.
- **Tanggal pengambilan** (§3.1.3, sumber Tabel 3.1): 8–22 Desember 2026, bukan 22 Desember saja.
- **Jadwal** (§3.4, Tabel 3.8): pengumpulan data tahap kedua ditandai selesai pada Desember 2026.

### Tambahan kedua, 25 Desember 2026: pembersihan data

Angka 3.288 pada bagian 1–9 **tidak berlaku lagi**. Setelah 240 balasan pemilik restoran dan ulasan
berbahasa Inggris dikeluarkan, datanya menjadi:

- **2.970 ulasan**; 69,6% bintang lima; 407 (13,7%) bintang satu atau dua.
- r01 467, r02 187, r04 198, r07 220, r09 513, r13 625, r17 391, r25 369.
- Jakarta Pusat 1.265, Jakarta Selatan 567, Jakarta Utara 513, Bekasi 625.

Naskah juga diubah pada: penyaringan ulasan dan rentang waktu r13 (§3.1.3), nama di Google Maps
(Tabel 3.1), porsi data berlabel (§3.1.3), empat keterbatasan (§3.1.7), dua hipotesis untuk RM 3
(awal Bab 3, §3.2), dan status iterasi prototipe 1 (§3.4).

### Tambahan ketiga, 25 Desember 2026: penyelarasan perilaku kode

- **Ulasan tanpa aspek** (§2.6, §2.13, FR-03 pada Tabel 3.2): ulasan yang semua aspeknya di bawah
  ambang 0,5 dicatat sebagai ulasan tanpa aspek.
- **Kata penanda** (§2.6, Lampiran 1): Tabel L1.1 memuat contoh; daftar lengkap dan aturan kata
  yang bergantung pada benda ada di `src/rra/preprocess/resources.py`.
- **Frasa dan rekomendasi per restoran** (§2.7, §3.1.5, Gambar 3.8).
- **F1 sentimen** (§2.13): dihitung pada aspek yang berhasil dideteksi, dilaporkan juga per kelas.
- **Bukti N-04** (Tabel 3.4): `reports/mutation.json`.

Setelah itu project disamakan dengan naskah tanpa mengubah naskah: hasil dan label data contoh tidak
lagi tampil sebagai hasil penelitian, "Hitung ulang" memberi pesan bila label belum ada dan langsung
mengirim peringkat (Gambar 3.7), κ dihitung dari label awal dan keputusan diskusi dicatat terpisah
(§3.1.4), leksikon mencakup contoh keluhan pada panduan dan diperiksa terhadap label (§2.4),
sensitivitas per restoran (§3.1.7), akurasi, jumlah fitur, spesifikasi perangkat, dan versi pustaka
tercatat (§1.1, §2.5, §3.1.6, §3.3), serta setiap kode kasus hanya ada di berkas pada Tabel 3.3.

---

## Tidak perlu diubah

- Gambar 3.1: kotak Validasi Pakar sudah menulis "W Kendall, ρ, uji tanda".
- Daftar Gambar dan Daftar Tabel: judul gambar dan tabel tidak berubah, jadi nomor halamannya
  tetap.
