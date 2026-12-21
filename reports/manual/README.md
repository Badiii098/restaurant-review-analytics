# Bukti pengujian manual

Kasus uji berjenis `manual` pada `config/kebutuhan.yaml` (N-01 dari `reports/benchmark.json`,
N-02 di folder ini) dicatat sebagai berkas JSON, satu berkas per kode kasus, misalnya `N-02.json`:

```json
{
  "kode": "N-02",
  "tanggal": "2027-02-10",
  "pelaksana": "Abdi",
  "lingkungan": "Python 3.11 dan 3.12 (GitHub Actions) + perangkat uji Tabel 3.6",
  "langkah": "Jalankan seluruh uji pada CI dan pada perangkat uji",
  "hasil": "lulus",
  "lampiran": ["tautan riwayat GitHub Actions"]
}
```

`hasil` bernilai `lulus` atau `gagal`. Dashboard (halaman Pengujian) membaca berkas ini.
Berkas yang belum ada ditampilkan sebagai "belum diuji", bukan sebagai lulus.

N-03 (cakupan per lapis) dan N-04 (skor mutasi) otomatis: buktinya `reports/coverage.json`
dari `python scripts/ukur_cakupan.py` dan `reports/mutation.json`/`reports/mutation.txt`
dari `python scripts/ukur_mutasi.py`.
