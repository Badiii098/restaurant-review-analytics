# Revisi PPT agar sesuai proposal final

Acuan: `1.PROPOSAL/FINAL/[Proposal] _Abdi-Arya-Pratama_2310511145.pdf`.

Berkas yang direvisi:
- **PPT2 Versi Lengkap Pembelaan** (57 slide). `DRAF/PPT Proposal Lengkap` isinya sama, jadi revisinya juga sama.
- **PPT1 Paparan 10 Menit** (14 slide).

Yang **sudah sesuai** dan tidak perlu diubah: judul, 5 lipatan berstrata restoran, waktu rata-rata dan maksimum ≤ 60 detik, dua pakar dengan Kendall W, bobot 0,4/0,4/0,2, dan data 8 restoran / 625 ulasan / 500 label.

---

## A. PPT2 Versi Lengkap Pembelaan

### Slide 11 · Rumusan Masalah (RM 2)
- **Lama:** Berapa persentase kasus uji unit, integrasi, dan sistem yang lulus, dan berapa waktu proses per 1.000 ulasan pada lingkungan uji yang dicatat?
- **Baru:** Seberapa memadai pengujian perangkat lunak prototipe, diukur dari cakupan kode per lapis dan skor mutasi pada lapis analitik, dan berapa waktu proses per 1.000 ulasan pada lingkungan uji yang dicatat?

### Slide 14 · Tujuan Penelitian
- **Baris 2, kolom Kriteria lulus**
  - **Lama:** Seluruh uji kritis lulus; waktu rata-rata ≤ 60 detik per 1.000 ulasan
  - **Baru:** Seluruh uji kritis lulus; cakupan baris setiap lapis Python ≥ 80%; skor mutasi lapis praproses dan modul keputusan ≥ 70%; rata-rata dan maksimum ≤ 60 detik per 1.000 ulasan
- **Baris 3, kolom Kriteria lulus**
  - **Lama:** … prasyarat κ ≥ 0,61 dan Macro-F1 sentimen ≥ 0,70
  - **Baru:** … prasyarat κ ≥ 0,61 serta Macro-F1 deteksi aspek dan Macro-F1 sentimen masing-masing ≥ 0,70

### Slide 20 · TF-IDF & SVM (kotak SVM linear)
- **Lama:** Sentimen: 3 kelas per aspek
- **Baru:** Sentimen: 3 kelas per aspek; masukannya klausa yang menyebut aspek itu (bila tidak ada, dipakai seluruh ulasan dan proporsinya dilaporkan)

### Slide 25 · Pengujian PL & Statistik
- **Lama:** Cakupan kode per lapis dengan pytest-cov; ambang KNF ditetapkan sebelum ukur
- **Baru:** Cakupan kode per lapis (pytest-cov) dan skor mutasi (mutmut) pada lapis praproses dan modul keputusan; ambang ditetapkan sebelum ukur

### Slide 26 · Kriteria Spearman > 0,60
- **Kotak ketiga**
  - **Lama:** 1/256 · p satu sisi terkecil Wilcoxon pada n = 8 restoran (≈ 0,0039)
  - **Baru:** 7 dari 8 · uji tanda menolak H0 bila minimal 7 restoran memiliki ρ > 0,60 (p = 0,035; 8 dari 8 → p = 0,0039)
- **Kalimat keputusan**
  - **Lama:** Keputusan di tingkat seluruh restoran: ρ tiap restoran diuji Wilcoxon satu sampel terhadap 0,60 (satu sisi, α = 0,05)
  - **Baru:** Keputusan di tingkat seluruh restoran: median ρ diuji dengan uji tanda satu sampel terhadap 0,60 (satu sisi, α = 0,05). Wilcoxon tidak dipakai karena menguji pseudo-median dan mengandaikan sebaran yang simetris.

### Slide 37 · Katalog Kebutuhan
- **FR-08, kolom Kriteria lulus**
  - **Lama:** 6 skenario sensitivitas; ρ per restoran & Wilcoxon
  - **Baru:** 6 skenario sensitivitas; ρ per restoran, uji tanda, dan uji tanda berpasangan terhadap urutan volume
- **Tambah dua baris di bawah KNF-02:**

| Kode | Kebutuhan | Kriteria lulus | Kasus uji |
|---|---|---|---|
| KNF-03 | Cakupan kode | Cakupan baris ≥ 80% pada setiap lapis Python (lapis 1–4 dan API) | N-03 |
| KNF-04 | Mutu pengujian | Skor mutasi ≥ 70% pada lapis praproses dan modul keputusan | N-04 |

### Slide 43 · Kasus Uji & Matriks Keterlacakan
- **Subjudul**
  - **Lama:** 20 kasus uji; …
  - **Baru:** 22 kasus uji; …
- **Baris U-08**
  - **Lama:** ρ, Wilcoxon, peringkat pertama
  - **Baru:** ρ, uji tanda, uji tanda berpasangan, peringkat pertama
- **Tambah dua baris di bawah N-02:**

| Kode | Yang diuji | Kebutuhan |
|---|---|---|
| N-03 | Cakupan baris per lapis ≥ 80% (pytest-cov) | KNF-03 |
| N-04 | Skor mutasi lapis praproses dan modul keputusan ≥ 70% (mutmut) | KNF-04 |

### Slide 44 · Pengujian Non-Fungsional
- **Tambah dua baris di bawah N-02:**

| Kode | Kondisi | Langkah | Kriteria lulus | Bukti |
|---|---|---|---|---|
| N-03 | Prototipe final, seluruh uji | Jalankan pytest dengan pytest-cov, laporan per lapis | Cakupan baris ≥ 80% pada setiap lapis | reports/coverage.json |
| N-04 | Lapis praproses dan modul keputusan | Jalankan mutmut; periksa mutan yang bertahan | Skor mutasi ≥ 70% (mutan ekuivalen dikeluarkan) | reports/mutation.txt |

### Slide 45 · Validasi Pakar
- **Langkah 5**
  - **Lama:** ρ & Wilcoxon
  - **Baru:** ρ & uji tanda
- **Langkah 4: tambahkan di akhir:** W < 0,70 → pakar boleh merevisi satu kali; bila tetap < 0,70, restoran ditandai dan uji diulang tanpa restoran itu.
- **Kotak keterbatasan**
  - **Lama:** … p terkecil 1/2⁸ ≈ 0,0039, sehingga satu–dua restoran yang tidak sesuai dapat membuat H0 tidak ditolak …
  - **Baru:** … uji tanda menolak H0 hanya bila minimal 7 dari 8 restoran memiliki ρ > 0,60 (p = 0,035), sehingga dua restoran yang tidak sesuai sudah membuat H0 tidak ditolak …

### Slide 46 · Pengujian Hipotesis
- **Baris RM 2**
  - **H0:** Ada uji kritis gagal, cakupan baris suatu lapis < 80%, skor mutasi < 70%, atau rata-rata maupun maksimum waktu > 60 s per 1.000
  - **H1:** Semua uji kritis lulus; cakupan ≥ 80% tiap lapis; skor mutasi ≥ 70%; rata-rata dan maksimum ≤ 60 s
  - **Prosedur:** Kriteria penerimaan (bukan uji statistik): pytest, pytest-cov, mutmut, benchmark 5 ulangan
  - **Bila H0 tidak ditolak:** Tambah atau perkuat kasus uji pada lapis yang lemah, telusuri tahap terlambat, lalu ukur ulang
- **Baris RM 3, kolom Prosedur**
  - **Lama:** Wilcoxon satu sampel satu sisi, α = 0,05; peringkat pertama
  - **Baru:** Uji tanda satu sampel satu sisi terhadap 0,60, α = 0,05 (H0 ditolak bila ≥ 7 dari 8 restoran ρ > 0,60); peringkat pertama
- **Tambah baris "3 (pembanding)":**
  - **H0:** Median selisih ρ komposit − ρ volume saja ≤ 0
  - **H1:** Median selisih > 0
  - **Prosedur:** Uji tanda berpasangan satu sisi, α = 0,05
  - **Bila H0 tidak ditolak:** Dilaporkan bahwa skor komposit belum terbukti memberi nilai tambah dibandingkan urutan volume saja
- **Catatan prasyarat**
  - **Lama:** … Macro-F1 sentimen ≥ 0,70 …
  - **Baru:** … Macro-F1 deteksi aspek dan Macro-F1 sentimen masing-masing ≥ 0,70 …

### Slide 47 · Alat & Bahan
- **Baris alat**
  - **Lama:** pytest · Vitest | Uji unit–sistem · komponen web
  - **Baru:** pytest · pytest-cov · mutmut · Vitest | Uji unit–sistem · cakupan per lapis · skor mutasi · komponen web

### Slide 53 · Antisipasi Pertanyaan
- **Lama:** Keputusan agregat dengan Wilcoxon; p terkecil 1/256 dinyatakan
- **Baru:** Keputusan agregat dengan uji tanda; H0 ditolak bila minimal 7 dari 8 restoran ρ > 0,60

### Slide 56 · Keterbatasan & Mitigasi
- **Lama:** Keputusan agregat (Wilcoxon); hasil negatif tetap dilaporkan
- **Baru:** Keputusan agregat (uji tanda); hasil negatif tetap dilaporkan

---

## B. PPT1 Paparan 10 Menit

### Slide 5 · Rumusan Masalah dan kriteria
- **RM 2:** ganti dengan teks RM 2 baru seperti pada Slide 11 di atas.
- **Kriteria RM 2**
  - **Lama:** Uji kritis lulus · rata-rata & maks ≤ 60 detik / 1.000 ulasan
  - **Baru:** Uji kritis lulus · cakupan ≥ 80% per lapis · skor mutasi ≥ 70% · rata-rata & maks ≤ 60 detik / 1.000 ulasan
- **Kriteria RM 3**
  - **Lama:** … Macro-F1 ≥ 0,70
  - **Baru:** … Macro-F1 aspek & sentimen ≥ 0,70

### Slide 7 · Landasan teori
- **Lama:** Unit–sistem–non-fungsional; κ Cohen, ρ Spearman, Wilcoxon, τ Kendall
- **Baru:** Unit–sistem–non-fungsional, cakupan kode & skor mutasi; κ Cohen, ρ Spearman, Kendall W, uji tanda, τ Kendall

### Slide 12 · Hipotesis
- **Kriteria RM 2**
  - **Lama:** Seluruh uji kritis lulus; rata-rata & maks ≤ 60 detik / 1.000 ulasan
  - **Baru:** Seluruh uji kritis lulus; cakupan ≥ 80% tiap lapis; skor mutasi ≥ 70%; rata-rata & maks ≤ 60 detik / 1.000 ulasan
- **Prosedur RM 3**
  - **Lama:** Wilcoxon satu sampel satu sisi, α = 0,05; aspek peringkat pertama
  - **Baru:** Uji tanda satu sampel satu sisi, α = 0,05 (≥ 7 dari 8 restoran ρ > 0,60); aspek peringkat pertama; pembanding: uji tanda berpasangan terhadap urutan volume
- **Prasyarat**
  - **Lama:** … Macro-F1 sentimen ≥ 0,70 …
  - **Baru:** … Macro-F1 aspek dan sentimen masing-masing ≥ 0,70 …

---

## C. Setelah PPT direvisi

1. Unggah PPT2 revisi ke sesi claude.ai sebelumnya, lalu minta transkrip narasi (.txt/.srt) dan tiga video per bab dibuat ulang.
2. Narasi lama keliru di empat bagian (menit 10:36, 13:13, 13:40, dan 12:36):
   - Wilcoxon → uji tanda
   - Uji-t → kriteria penerimaan langsung terhadap ambang
   - 10 lipatan → 5 lipatan berstrata restoran
   - 5 KNF (offline, 3 detik, peramban) → 4 KNF (waktu, Python, cakupan, mutasi)
