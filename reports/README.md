# Catatan tentang isi direktori ini

**Seluruh berkas di direktori ini dihasilkan dari data contoh, bukan dari data
penelitian.** Direktori `reports/` tidak disertakan pada repositori
(`.gitignore`), dan berkas-berkas ini hanya muncul setelah Anda menjalankan
`python -m rra.cli run`.

## Mengapa datanya "terlalu bagus"

`python -m rra.cli sample-data` membangkitkan ulasan dari **templat**: kalimat
disusun dari daftar frasa yang sudah terhubung dengan aspek dan sentimennya.
Akibatnya tugas klasifikasi menjadi nyaris terpisah sempurna dan angka
kinerjanya mendekati 1,00.

Itu **wajar dan disengaja**: tujuan data contoh adalah memastikan seluruh alur
(dari berkas mentah sampai rekomendasi) berjalan dan menghasilkan angka yang
dapat diperiksa, bukan mengukur kinerja model.

## Yang tidak boleh dilakukan

1. **Jangan melaporkan angka dari data contoh sebagai hasil penelitian.**
   Angka pada Bab IV harus berasal dari ulasan sesungguhnya yang Anda
   kumpulkan dan labeli secara manual.
2. **Jangan menyimpulkan kinerja model dari data contoh.** Macro-F1 SVM baru
   bermakna pada data nyata yang memuat variasi bahasa, salah tulis, dan
   campur kode.
3. **Jangan menyesuaikan ambang KNF setelah melihat angka ini.** Ambang sudah
   ditetapkan lebih dahulu pada `docs/PENGUJIAN.md`.

## Berkas yang muncul di sini

| Berkas | Isi |
|---|---|
| `prioritas-*.csv` | peringkat prioritas beserta komponen skornya |
| `frasa_keluhan-*.csv` | frasa keluhan dominan per aspek |
| `prediksi-*.csv` | aspek dan sentimen hasil klasifikasi per ulasan |
| `cakupan_aspek-*.csv` | sebaran aspek pada data |
| `laporan-*.md` | ringkasan lengkap dalam bentuk Markdown |
| `evaluasi.json` | validasi silang 5 lipatan berstrata restoran (benih 42), rincian per lipatan, Macro-F1 ulasan campuran (klausa vs seluruh ulasan) |
| `benchmark.json` | lima ulangan (cache dibersihkan antar-ulangan): waktu latih, waktu analisis, milidetik per ulasan |
| `kappa.json` | κ Cohen empat kategori (tidak dibahas, positif, netral, negatif), keseluruhan dan per aspek |
| `pilot_sebaran.json` | pilot sebaran kelas 100 ulasan pertama, proyeksi ke 500 ulasan |
| `temuan_bab4.json` | korelasi Volume–Keragaman, ulasan tanpa aspek, keluhan pada ulasan bintang 3–5 |
| `sensitivitas.json` | uji sensitivitas bobot ±10% |
| `uji_pakar.json` | ρ per restoran, uji tanda, uji tanda berpasangan terhadap urutan volume, Kendall W, kesesuaian peringkat 1 |

Untuk memakai data Anda sendiri, ikuti urutan pada `docs/ALUR.md` bagian 6.
