# Penyelarasan Project dengan Proposal — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Membuat kode, katalog kebutuhan, dan dokumen repositori sesuai dengan metode pada proposal final.

**Architecture:** Perubahan mengikuti lima lapis yang sudah ada. Lapis 3 (model) membaca klausa per aspek. Lapis analisis (`rra.analysis`) mengganti Wilcoxon dengan uji tanda. Keputusan hipotesis (`rra.analysis.hypotheses`) membaca bukti cakupan dan mutasi. Katalog `config/kebutuhan.yaml` tetap menjadi satu-satunya sumber FR/KNF.

**Tech Stack:** Python 3.11/3.12, scikit-learn, scipy, pytest, pytest-cov, mutmut, GitHub Actions.

**Spec:** `/run/media/abdi/Data/0.KEMAHASISWAAN/SEMESTER 7/1.PROPOSAL/FINAL/[Proposal] _Abdi-Arya-Pratama_2310511145.pdf`. Rujukan terpenting: subbab 2.6, 2.12, 2.13, 2.14, 3.1.7, 3.2, serta Tabel 3.2–3.5.

## Global Constraints

- Ambang ρ: median ρ > 0,60 dengan α = 0,05, satu sisi. Restoran dengan ρᵢ tepat 0,60 dikeluarkan.
- Uji tanda: p = Σₖ₌ₛⁿ C(n,k)·(1/2)ⁿ. Pada n = 8: S = 8 → p = 0,00390625; S = 7 → p = 0,03515625; S = 6 → p = 0,14453125.
- Pakar: dua orang (praktisi, akademisi). W = (1 + ρ)/2 dengan ambang W < 0,70. Urutan gabungan = rata-rata peringkat; seri dipecah dengan urutan pakar praktisi.
- RM2 diputuskan langsung terhadap ambang (tanpa uji-t): seluruh uji kritis lulus, rata-rata **dan** maksimum ≤ 60 detik per 1.000 ulasan (5 ulangan), cakupan baris ≥ 80% per lapis, skor mutasi ≥ 70%.
- Lapis yang diukur cakupannya: L1 `src/rra/io_layer/`, L2 `src/rra/preprocess/`, L3 `src/rra/models/`, L4 `src/rra/decision/`, 5a `src/rra/api/`.
- Mutasi hanya pada `src/rra/preprocess/` dan `src/rra/decision/`. Mutan ekuivalen dikeluarkan dan dicatat.
- Prasyarat RM3: κ ≥ 0,61, Macro-F1 aspek ≥ 0,70, dan Macro-F1 sentimen ≥ 0,70. Bila tidak terpenuhi, uji tetap dijalankan dengan catatan.
- Validasi silang memakai 5 lipatan, benih tetap 42, berstrata menurut restoran.
- Commit format `tipe(scope): pesan`, di branch fitur (bukan `main`), dan test dijalankan sebelum commit.

## Review Focus

1. Ulasan tanpa klausa yang memuat penanda aspek: sentimen aspek itu memakai seluruh ulasan, tidak error, dan dihitung dalam proporsi fallback. (Task 4)
2. Model `.joblib` lama yang disimpan sebelum perubahan Task 4: `load` tetap berhasil atau menolak dengan pesan jelas, bukan crash. (Task 4)
3. CSV pakar yang hanya berisi satu pakar, atau aspeknya kurang dari lima: restoran dilewati dengan alasan, dan uji berjalan pada sisanya. (Task 2)
4. `reports/coverage.json` atau `reports/mutation.json` belum ada: H2 berstatus `belum_tersedia` beserta perintah pembuatnya, bukan `tolak_h0 = False`. (Task 3)
5. Semua selisih ρ berpasangan bernilai nol: uji tanda berpasangan mengembalikan n = 0 dan `tolak_h0 = False`, tanpa pembagian nol. (Task 1)

---

### Task 1: Uji tanda, uji tanda berpasangan, Kendall W, urutan gabungan

**Files:**
- Modify: `src/rra/analysis/expert.py`
- Test: `tests/test_expert.py`

**Interfaces:**
- Produces:
  - `uji_tanda(rhos: Iterable[float | None], threshold: float = 0.60, alpha: float = 0.05) -> dict` → kunci `n, s, median, p, tolak_h0, dikeluarkan`
  - `uji_tanda_berpasangan(rho_a: Mapping[str, float | None], rho_b: Mapping[str, float | None], alpha: float = 0.05) -> dict` → kunci `n, s, median_selisih, p, tolak_h0`
  - `kendall_w_dua(urut_1: Sequence[str], urut_2: Sequence[str]) -> float | None`
  - `urutan_gabungan(praktisi: Sequence[str], akademisi: Sequence[str]) -> list[str]`
  - `uji_median_rho` dihapus. `spearman_per_restaurant` dan `top1_agreement` tetap.

- [ ] **Step 1: Tulis uji yang gagal** (ganti uji Wilcoxon lama dan tandai `pytest.mark.kasus("U-08")`)

```python
def test_uji_tanda_delapan_dari_delapan():
    h = uji_tanda([0.7] * 8)
    assert h["s"] == 8 and h["p"] == pytest.approx(0.00390625) and h["tolak_h0"]

def test_uji_tanda_tujuh_dari_delapan_tolak():
    assert uji_tanda([0.7] * 7 + [0.1])["p"] == pytest.approx(0.03515625)

def test_uji_tanda_enam_dari_delapan_tidak_tolak():
    h = uji_tanda([0.7] * 6 + [0.1, 0.2])
    assert h["p"] == pytest.approx(0.14453125) and not h["tolak_h0"]

def test_rho_tepat_ambang_dan_none_dikeluarkan():
    h = uji_tanda([0.6, None, 0.7, 0.8])
    assert h["n"] == 2 and h["dikeluarkan"] == 2

def test_berpasangan_selisih_nol_dikeluarkan():
    h = uji_tanda_berpasangan({"a": 0.9, "b": 0.5}, {"a": 0.9, "b": 0.5})
    assert h["n"] == 0 and h["p"] is None and not h["tolak_h0"]

def test_berpasangan_komposit_lebih_baik():
    a = {k: 0.9 for k in "abcdefgh"}; b = {k: 0.3 for k in "abcdefgh"}
    assert uji_tanda_berpasangan(a, b)["p"] == pytest.approx(0.00390625)

def test_kendall_w_dua_identik_dan_terbalik():
    u = ["makanan", "pelayanan", "harga", "suasana", "fasilitas"]
    assert kendall_w_dua(u, u) == 1.0 and kendall_w_dua(u, u[::-1]) == 0.0

def test_urutan_gabungan_seri_dipecah_praktisi():
    p = ["harga", "makanan", "pelayanan", "suasana", "fasilitas"]
    a = ["makanan", "harga", "pelayanan", "suasana", "fasilitas"]
    assert urutan_gabungan(p, a)[:2] == ["harga", "makanan"]
```

- [ ] **Step 2: Jalankan dan pastikan gagal.** Perintah: `pytest tests/test_expert.py -v`. Hasil yang diharapkan: ImportError untuk `uji_tanda`.
- [ ] **Step 3: Implementasi di `expert.py`.** p dihitung dengan `scipy.stats.binom.sf(s - 1, n, 0.5)`. Bila n = 0, kembalikan `p = None` dan `tolak_h0 = False`. W = (1 + ρ)/2 dengan ρ dari `_rho`. Perbarui docstring modul: uji tanda, bukan Wilcoxon.
- [ ] **Step 4: Jalankan uji sampai lulus.** Perintah: `pytest tests/test_expert.py -v`.
- [ ] **Step 5: Commit** `feat(analisis): uji tanda satu sampel dan berpasangan menggantikan Wilcoxon`

### Task 2: Skrip uji pakar dua pakar + pembanding urutan volume

**Files:**
- Modify: `scripts/uji_pakar.py`, `data/reference/urutan_pakar_template.csv`
- Test: `tests/test_expert.py` (fungsi murni dipindah ke `src/rra/analysis/expert.py`)

**Interfaces:**
- Consumes: semua fungsi dari Task 1.
- Produces:
  - Format CSV baru: `restoran,pakar,aspek,peringkat_pakar` dengan `pakar ∈ {praktisi, akademisi}`.
  - `laporan_pakar(sistem: Mapping[str, list[str]], volume: Mapping[str, list[str]], pakar: Mapping[str, Mapping[str, list[str]]]) -> dict` di `expert.py`. Kunci laporan: `rho_per_restoran` (terhadap gabungan), `rho_per_pakar`, `w_per_restoran`, `restoran_bertanda` (W < 0,70), `uji_median` (uji_tanda), `uji_median_tanpa_bertanda`, `rho_volume_per_restoran`, `uji_pembanding` (uji_tanda_berpasangan komposit vs volume), `kesesuaian_peringkat_1`, `peringkat_sistem`, `restoran_dilewati`.
  - Urutan volume diambil dari `AspectPriority.volume` (urut menurun, seri dipecah dengan `rank`).

- [ ] **Step 1: Tulis uji yang gagal.** Nama uji: `test_laporan_pakar_menandai_w_rendah_dan_menguji_pembanding`. Gunakan 8 restoran sintetis; satu restoran punya pakar berurutan terbalik. Assert: `"r1" in laporan["restoran_bertanda"]`, `laporan["uji_median_tanpa_bertanda"]["n"] == 7`, dan kunci `uji_pembanding` ada. Tambahkan juga `test_laporan_pakar_melewati_restoran_satu_pakar`. Assert: restoran dengan satu pakar ada di `restoran_dilewati` dan tidak ada di `rho_per_restoran`.
- [ ] **Step 2: Jalankan dan pastikan gagal.**
- [ ] **Step 3: Implementasi `laporan_pakar`, lalu sederhanakan `uji_pakar.py`.** Skrip hanya membaca CSV per pakar, menghitung `peringkat_sistem` dan urutan volume, lalu memanggil `laporan_pakar` dan menulis `reports/uji_pakar.json`. Perbarui template CSV: setiap restoran × 2 pakar × 5 aspek.
- [ ] **Step 4: Jalankan uji sampai lulus.** Perintah: `pytest tests/test_expert.py -v`.
- [ ] **Step 5: Commit** `feat(pakar): dua pakar, Kendall W, urutan gabungan, dan uji pembanding volume`

> Di luar kode: pengambilan 20 ulasan berstrata (1–2, 3, 4–5; minimal 2 per kelompok; sisa pembulatan ke kelompok terbesar) dibuat sebagai `scripts/sampel_pakar.py` dengan fungsi murni `alokasi_strata(jumlah: Mapping[str, int], total: int = 20, minimum: int = 2) -> dict[str, int]` di `src/rra/io_layer/scope.py`. Uji: `alokasi_strata({"1-2": 10, "3": 10, "4-5": 80}) == {"1-2": 2, "3": 2, "4-5": 16}`, dan jumlahnya selalu 20. Commit `feat(pakar): sampel 20 ulasan berstrata per restoran`.

### Task 3: Keputusan hipotesis H2 dan H3 sesuai Tabel 3.5

**Files:**
- Modify: `src/rra/analysis/hypotheses.py`, `src/rra/services/tahap.py:337-350`
- Test: `tests/test_hypotheses.py`

**Interfaces:**
- Consumes: `uji_tanda`, laporan dari Task 2, dan berkas dari Task 6 (`reports/coverage.json` dengan bentuk `{"per_lapis": {"L1": 85.2, ...}}`, `reports/mutation.json` dengan bentuk `{"skor": 74.1, "terbunuh": int, "total": int, "ekuivalen": int}`).
- Produces:
  - `uji_h2(benchmark: dict | None, junit: dict | None, katalog: Katalog, cakupan: dict | None, mutasi: dict | None) -> dict`
  - `uji_h3(laporan_pakar: dict | None, prasyarat: dict | None = None) -> list[dict]` → dua entri: utama dan pembanding (rm = 3, `jenis` = `"utama"` / `"pembanding"`).
  - Konstanta `AMBANG_CAKUPAN = 80.0`, `AMBANG_MUTASI = 70.0`, `AMBANG_KAPPA = 0.61`, `AMBANG_F1 = 0.70`.

- [ ] **Step 1: Tulis uji yang gagal.**
  - `test_h2_tanpa_uji_t_maksimum_melebihi_60_tidak_tolak`: rata-rata 50 dan satu ulangan 61 → `tolak_h0 is False`, `p is None`.
  - `test_h2_cakupan_satu_lapis_79_tidak_tolak`.
  - `test_h2_mutasi_69_tidak_tolak`.
  - `test_h2_tanpa_cakupan_belum_tersedia`: `status == "belum_tersedia"`.
  - `test_h3_mengembalikan_utama_dan_pembanding`.
  - `test_h3_prasyarat_tidak_terpenuhi_dicatat`: κ = 0,55 → `catatan` memuat "prasyarat".
  - Hapus uji H2 yang menguji uji-t atau simpangan baku sebagai dasar keputusan.
- [ ] **Step 2: Jalankan dan pastikan gagal.**
- [ ] **Step 3: Implementasi.** Buang `ttest_1samp`. Simpangan baku tetap dilaporkan, tetapi tidak dipakai untuk keputusan. Perbarui teks `_TEKS[2]` dan `_TEKS[3]` sesuai Tabel 3.5. `tahap.py` membaca `reports/coverage.json`, `reports/mutation.json`, serta κ dan Macro-F1 dari laporan evaluasi yang sudah ada, lalu meratakan daftar H3.
- [ ] **Step 4: Jalankan uji sampai lulus.** Perintah: `pytest tests/test_hypotheses.py tests/test_api.py -v`.
- [ ] **Step 5: Commit** `fix(hipotesis): H2 langsung terhadap ambang, H3 uji tanda dan pembanding`

### Task 4: Masukan sentimen per klausa aspek (subbab 2.6)

**Files:**
- Modify: `src/rra/preprocess/resources.py` (pindahkan `_clause_matches` dari `decision/phrases.py` menjadi fungsi publik), `src/rra/decision/phrases.py` (pakai fungsi itu), `src/rra/models/base.py`, `src/rra/models/sklearn_base.py`, `src/rra/pipeline.py`, `src/rra/evaluate.py`, `src/rra/cli.py:245`
- Test: `tests/test_models.py`, `tests/test_preprocess.py`

**Interfaces:**
- Produces:
  - `klausa_cocok(klausa: str, kata_kunci: Sequence[str]) -> bool` dan `teks_aspek(klausa: Sequence[str], aspek: str, cadangan: str) -> tuple[str, bool]` di `resources.py`. Nilai bool `True` berarti fallback ke seluruh ulasan.
  - `AspectSentimentModel.fit(texts, aspect_labels, sentiment_labels, clauses: Sequence[Sequence[str]] | None = None)` dan `predict(texts, clauses: Sequence[Sequence[str]] | None = None)`. Bila `clauses=None`, setiap ulasan dianggap tanpa klausa, sehingga fallback ke seluruh teks (perilaku lama).
  - `predict_with_ids(texts, review_ids, clauses=None)`.
  - Atribut `SklearnAspectSentimentModel.proporsi_fallback: dict[str, float]` per aspek, diisi saat `predict` dan dimuat di `describe()`.
  - `Pipeline.training_arrays` mengembalikan 4-tuple `(texts, aspects, sentiments, clauses)`.

- [ ] **Step 1: Tulis uji yang gagal.**
  - `test_teks_aspek_hanya_klausa_aspek`: `teks_aspek(["makanannya enak", "parkirnya susah"], "fasilitas", "x") == ("parkirnya susah", False)`.
  - `test_teks_aspek_fallback`: tanpa penanda → `("x", True)`.
  - `test_sentimen_dibaca_per_klausa`: latih pada data kecil dengan `clauses`; ulasan campuran "makanannya enak tapi parkirnya susah" diprediksi makanan = positif dan fasilitas = negatif.
  - `test_model_lama_tanpa_klausa_tetap_jalan`: `predict(texts)` tanpa `clauses` lulus kontrak.
  - `test_proporsi_fallback_dilaporkan`: kunci `proporsi_fallback` ada di `describe()`.
- [ ] **Step 2: Jalankan dan pastikan gagal.**
- [ ] **Step 3: Implementasi.** Deteksi aspek tetap membaca TF-IDF seluruh ulasan. Model sentimen aspek *a* dilatih dan diprediksi pada `vectorizer.transform(teks_aspek(...)[0])`. `save` menyimpan versi format. `load` pada berkas tanpa versi tetap jalan dengan `clauses` diabaikan.
- [ ] **Step 4: Jalankan seluruh uji sampai lulus.** Perintah: `pytest tests -q`.
- [ ] **Step 5: Commit** `feat(model): sentimen per aspek dibaca dari klausa yang menyebut aspek`

### Task 5: Label anotasi untuk ulasan berlabel + validasi silang 5 lipatan berstrata restoran

**Files:**
- Modify: `src/rra/pipeline.py`, `src/rra/evaluate.py`, `config/default.yaml:62,84`
- Test: `tests/test_pipeline.py`, `tests/test_evaluate.py`

**Interfaces:**
- Produces:
  - Di `Pipeline.run`, prediksi untuk `review_id` yang ada di label diganti `Prediction` dari label anotasi (confidence 1.0) sebelum modul keputusan. `PipelineOutput.n_label_dipakai: int`.
  - `cross_validate(..., folds: int = 5, seed: int = 42, groups: Sequence[str] | None = None)`. Bila `groups` diberikan, pembagi memakai `StratifiedKFold` pada label restoran. Hasil memuat `sebaran_kelas_per_lipatan`.
  - `evaluation.folds: 5` dan `model.cv_folds: 5` di config.

- [ ] **Step 1: Tulis uji yang gagal.** `test_ulasan_berlabel_memakai_label_anotasi`: modul keputusan menerima sentimen dari label, bukan dari model. `test_lipatan_berstrata_restoran`: setiap lipatan memuat semua restoran. `test_default_lima_lipatan`.
- [ ] **Step 2: Jalankan dan pastikan gagal.**
- [ ] **Step 3: Implementasi.** CLI `evaluate` mengirim `groups` dari kolom restoran.
- [ ] **Step 4: Jalankan uji sampai lulus.** Perintah: `pytest tests -q`.
- [ ] **Step 5: Commit** `fix(evaluasi): label anotasi untuk ulasan berlabel dan 5 lipatan berstrata restoran`

### Task 6: Cakupan per lapis (pytest-cov) dan skor mutasi (mutmut)

**Files:**
- Create: `scripts/ukur_cakupan.py`, `scripts/ukur_mutasi.py`, `config/mutan_ekuivalen.txt`
- Modify: `pyproject.toml` (dev deps `mutmut`, `[tool.mutmut]`), `requirements.txt`, `.github/workflows/ci.yml`
- Test: `tests/test_mutu_uji.py`

**Interfaces:**
- Produces:
  - `ringkas_cakupan(coverage_json: dict) -> dict` → `{"per_lapis": {"L1": float, "L2": float, "L3": float, "L4": float, "5a": float}, "lulus": bool}`, ditulis ke `reports/coverage.json`.
  - `skor_mutasi(status: Mapping[str, str], ekuivalen: set[str]) -> dict` → `{"skor", "terbunuh", "total", "ekuivalen", "bertahan": list[str]}`, ditulis ke `reports/mutation.json` + `reports/mutation.txt`.
  - `[tool.mutmut] paths_to_mutate = ["src/rra/preprocess/", "src/rra/decision/"]`.

- [ ] **Step 1: Tulis uji yang gagal** untuk dua fungsi murni (data sintetis). Kasus yang diuji: lapis dihitung dari prefiks path; mutan ekuivalen keluar dari penyebut; status selain `killed`/`survived` (timeout) dihitung sebagai terbunuh. Tandai uji dengan `kasus("N-03")` untuk cakupan dan `kasus("N-04")` untuk mutasi.
- [ ] **Step 2: Jalankan dan pastikan gagal.**
- [ ] **Step 3: Implementasi.** `ukur_cakupan.py` menjalankan `pytest --cov=src/rra --cov-report=json:reports/coverage_raw.json`, lalu meringkas. `ukur_mutasi.py` menjalankan `mutmut run`, lalu membaca status mutan. **Cek format keluaran `mutmut results` versi terpasang dulu** (`mutmut --help`) sebelum menulis parser. CI menambahkan langkah `python scripts/ukur_cakupan.py`. Mutmut **tidak** dijalankan di CI karena lambat; mutmut dijalankan manual pada prototipe final.
- [ ] **Step 4: Jalankan uji sampai lulus, lalu jalankan kedua skrip sekali dan catat angkanya.**
- [ ] **Step 5: Commit** `feat(pengujian): cakupan per lapis dan skor mutasi`

### Task 7: Katalog kebutuhan, dokumen, dan README sesuai Tabel 3.2–3.4

**Files:**
- Modify: `config/kebutuhan.yaml`, `tests/test_traceability.py:21`, `tests/test_e2e_web.py:103`, `frontend/src/pages/Pengujian.tsx:14`, `README.md`, `docs/PENGUJIAN.md`, `docs/ARSITEKTUR.md`, `scripts/buat_prd.py:453,460-465,522,547,557`

**Interfaces:**
- Consumes: kasus U-08, N-03, dan N-04 dari Task 1 dan Task 6.
- Produces: katalog dengan FR-01..FR-08 dan KNF-01..KNF-04, teks persis Tabel 3.2:
  - KNF-01: Waktu analisis 1.000 ulasan, rata-rata dan maksimum ≤ 60 detik dari lima ulangan → N-01 (manual, bukti `reports/benchmark.json`).
  - KNF-02: Lingkungan, uji lulus di Python 3.11 dan 3.12 → N-02 (manual, bukti riwayat GitHub Actions).
  - KNF-03: Cakupan baris ≥ 80% pada setiap lapis Python → N-03 (otomatis, `test_mutu_uji.py`).
  - KNF-04: Skor mutasi ≥ 70% pada lapis praproses dan modul keputusan → N-04 (otomatis, `test_mutu_uji.py`).
  - FR-08: kriterianya "Enam skenario sensitivitas; ρ per restoran, uji tanda, dan uji tanda berpasangan terhadap urutan volume". U-08 dinamai sesuai Tabel 3.3.

- [ ] **Step 1: Ubah asersi di `test_traceability.py`** menjadi `range(1, 5)` untuk KNF, lalu jalankan dan pastikan gagal.
- [ ] **Step 2: Perbarui `kebutuhan.yaml`.** Uji waktu muat halaman di `test_e2e_web.py:103` diberi tanda `S-03`, bukan `N-03`.
- [ ] **Step 3: Perbarui teks di README dan dokumen.** Judul README memakai judul proposal. Ganti "Wilcoxon" dengan "uji tanda". Halaman Pengujian menyebut "KNF-01 sampai KNF-04". Perbarui baris terkait di `buat_prd.py`.
- [ ] **Step 4: Verifikasi.** Perintah: `pytest tests -q && (cd frontend && npx vitest run) && ruff check src scripts tests`. Lalu `grep -rni wilcoxon src scripts docs README.md config` tidak boleh menyisakan hasil selain alasan penolakannya.
- [ ] **Step 5: Commit** `docs(kebutuhan): selaraskan katalog FR/KNF dan dokumen dengan proposal final`

---

## Urutan dan ketergantungan

Task 1 → Task 2 → Task 3 (Task 3 juga butuh format berkas dari Task 6). Task 4 → Task 5 (keduanya mengubah `pipeline.py` dan `evaluate.py`). Task 6 berdiri sendiri. Task 7 terakhir.

Setelah Task 4 dan Task 5, Macro-F1 dan peringkat prioritas bisa berubah. Jalankan ulang `python -m rra.cli evaluate` dan `python -m rra.cli run`, lalu catat angka barunya sebagai iterasi prototipe.
