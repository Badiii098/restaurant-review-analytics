"""Lapis 5a — layanan per tahap penelitian.

Setiap fungsi membaca bukti satu tahap pada diagram SDLC Prototipe dan
mengembalikan ``dict`` siap-JSON. Fungsi tidak pernah memalsukan angka: bila
sumbernya belum ada, ia mengembalikan ``status = "belum_tersedia"`` beserta
perintah yang membuatnya.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from rra.config import Config

SELESAI = "selesai"
BELUM = "belum_tersedia"
TARGET_ANOTASI = 500

TAHAPAN = [
    {"kode": "data", "nama": "Pengumpulan Data", "keterangan": "8 restoran"},
    {"kode": "anotasi", "nama": "Anotasi Data", "keterangan": "500 ulasan, kappa"},
    {"kode": "kebutuhan", "nama": "Analisis Kebutuhan", "keterangan": "FR, KNF"},
    {"kode": "desain", "nama": "Desain Cepat", "keterangan": "arsitektur, kontrak"},
    {"kode": "iterasi", "nama": "Prototipe dan Pemodelan NLP", "keterangan": "iterasi 1–2, Macro-F1"},
    {"kode": "hasil", "nama": "Hasil dan Prioritas", "keterangan": "skor 0–100, frasa, rekomendasi"},
    {"kode": "pengujian", "nama": "Pengujian Perangkat Lunak", "keterangan": "unit, integrasi, sistem, KNF"},
    {"kode": "pakar", "nama": "Validasi Pakar", "keterangan": "ρ Spearman, uji tanda"},
    {"kode": "kesimpulan", "nama": "Analisis Hasil dan Kesimpulan", "keterangan": "H1–H3"},
]


def _belum(langkah: str, **lain: Any) -> dict:
    return {"status": BELUM, "langkah": langkah, **lain}


#: Langkah membuat hasil: anotasi harus selesai lebih dahulu.
LANGKAH_ANALISIS = ("selesaikan anotasi, lalu python scripts/merge_labels.py --lengkap ; "
                    "python -m rra.cli run")


def _json(path: Path) -> Any | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _laporan(cfg: Config) -> Path:
    return cfg.path("paths.reports")


def _katalog(cfg: Config):
    from rra.requirements import muat_katalog  # noqa: PLC0415

    return muat_katalog(cfg.root / "config" / "kebutuhan.yaml")


def _junit(cfg: Config) -> dict | None:
    from rra.junit import ringkas_junit  # noqa: PLC0415

    return ringkas_junit(_laporan(cfg) / "pytest.xml")


def _gudang(cfg: Config):
    from rra.storage.repository import ResultRepository  # noqa: PLC0415

    return ResultRepository(cfg.path("paths.db_path"))


def _id_ulasan(cfg: Config) -> set[str] | None:
    """Kode seluruh ulasan pada berkas ulasan yang dipakai; ``None`` bila berkas belum ada."""
    import pandas as pd  # noqa: PLC0415

    berkas = cfg.path("paths.reviews_file")
    if not berkas.exists():
        return None
    return set(pd.read_csv(berkas, usecols=["review_id"], dtype=str)["review_id"])


def _run_terakhir(cfg: Config, gudang: Any) -> dict | None:
    """Hasil terakhir, hanya bila berasal dari ulasan yang dipakai sekarang.

    Setelah data contoh diganti ulasan asli, basis data masih menyimpan hasil data
    contoh. Hasil itu tidak ditampilkan agar tidak terbaca sebagai hasil penelitian.
    """
    run = gudang.load_run()
    ada = _id_ulasan(cfg)
    if run is None or ada is None:
        return run
    return run if gudang.load_review_ids(run["run_id"]) <= ada else None


def _data_contoh(cfg: Config) -> bool:
    meta = _json(cfg.path("paths.reference") / "dataset_meta.json") or {}
    return bool(meta.get("data_contoh", False))


PERINGATAN_CONTOH = "Ulasan adalah data contoh sintetis, bukan ulasan Google Maps."


# --------------------------------------------------------------------------- #
def status(cfg: Config) -> dict:
    from rra import __version__  # noqa: PLC0415

    gudang = _gudang(cfg)
    run = _run_terakhir(cfg, gudang)
    return {"status": SELESAI, "versi": __version__, "model": cfg.get("model.name"),
            "basis_data": cfg.path("paths.db_path").name,
            "hasil_terakhir": run["run_id"] if run else None,
            "tahapan": TAHAPAN}


def data(cfg: Config) -> dict:
    import pandas as pd  # noqa: PLC0415

    from rra.io_layer.scope import load_candidates, ringkas_sampel  # noqa: PLC0415

    daftar = cfg.root / "config" / "restaurants.csv"
    kandidat = load_candidates(daftar) if daftar.exists() else []
    sampel = ringkas_sampel(
        daftar, cfg.path("paths.raw") / "maps", n=int(cfg.get("sampling.n_restoran", 8)),
        rentang=tuple(int(t) for t in cfg.get("sampling.rentang_tahun", [2021, 2026])),
        maks_per_kategori=int(cfg.get("sampling.maks_per_kategori", 1)),
        batas=int(cfg.get("sampling.batas_target", 625)))

    ulasan: dict[str, Any] = {"total": 0, "per_restoran": {}, "rating": {}, "tahun": {}}
    berkas = cfg.path("paths.reviews_file")
    if berkas.exists():
        frame = pd.read_csv(berkas, dtype=str).fillna("")
        ulasan["total"] = int(len(frame))
        if "restaurant" in frame:
            ulasan["per_restoran"] = {k: int(v) for k, v in frame["restaurant"].value_counts().items() if k}
        if "rating" in frame:
            ulasan["rating"] = {k: int(v) for k, v in sorted(Counter(
                r.split(".")[0] for r in frame["rating"] if r).items())}
        if "date" in frame:
            ulasan["tahun"] = {k: int(v) for k, v in sorted(Counter(
                d[:4] for d in frame["date"] if d[:4].isdigit()).items())}
    meta = _json(cfg.path("paths.reference") / "dataset_meta.json") or {}
    return {"status": SELESAI if ulasan["total"] else BELUM,
            "langkah": "python -m rra.cli sample-data --n 2000 atau scripts/import_reviews.py",
            "data_contoh": bool(meta.get("data_contoh", False)),
            "kandidat": len(kandidat),
            "sampling": {"n": sampel["n"], "teknik": cfg.get("sampling.teknik", "purposive"),
                         "rentang_tahun": sampel["rentang"], "batas_target": sampel["batas_target"],
                         "maks_per_kategori": sampel["maks_per_kategori"],
                         "ditetapkan": sampel["ditetapkan"], "restoran": sampel["restoran"],
                         "target_total": sampel["target_total"],
                         "langkah": "isi kolom sampel di config/restaurants.csv, lalu python scripts/pilih_restoran.py"},
            "ulasan": ulasan}


def anotasi(cfg: Config) -> dict:
    import pandas as pd  # noqa: PLC0415

    berlabel = 0
    label = cfg.path("paths.reference") / "labels.csv"
    if label.exists():
        # hanya label milik ulasan yang dipakai; label data contoh tidak dihitung
        kode = set(pd.read_csv(label, dtype=str)["review_id"].dropna())
        ada = _id_ulasan(cfg)
        berlabel = len(kode if ada is None else kode & ada)
    kappa = _json(_laporan(cfg) / "kappa.json")
    dasar = {"target": TARGET_ANOTASI, "berlabel": berlabel,
             "progres": round(min(berlabel / TARGET_ANOTASI, 1.0) * 100, 1)}
    if kappa is None:
        return _belum("python scripts/compute_kappa.py --first data/reference/anotator_1.csv "
                      "--second data/reference/anotator_2.csv --out reports/kappa.json", **dasar)
    return {"status": SELESAI, **dasar, "kappa": kappa}


def kebutuhan(cfg: Config) -> dict:
    from rra.requirements import persen_terlacak  # noqa: PLC0415

    katalog = _katalog(cfg)
    junit = _junit(cfg)
    per_kasus = (junit or {}).get("per_kasus", {})
    folder = cfg.root
    kasus = []
    for c in katalog.kasus:
        if c["jenis"] == "manual":
            bukti = _json(folder / c["bukti"]) if c.get("bukti") else None
            hasil = (bukti or {}).get("hasil") if isinstance(bukti, dict) and "hasil" in bukti else (
                "ada_bukti" if bukti is not None else "belum_diuji")
        else:
            hasil = per_kasus.get(c["kode"], "belum_dijalankan")
        kasus.append({**c, "hasil": hasil})
    return {"status": SELESAI, "persen_terlacak": persen_terlacak(katalog),
            "junit_tersedia": junit is not None,
            "langkah": "python -m pytest tests --junitxml=reports/pytest.xml",
            "kebutuhan": katalog.kebutuhan, "kasus": kasus}


def desain(cfg: Config) -> dict:
    import dataclasses  # noqa: PLC0415

    from rra import contracts  # noqa: PLC0415

    lapis = [
        {"no": 1, "nama": "Akuisisi & Validasi Data", "modul": "rra.io_layer"},
        {"no": 2, "nama": "Praproses Teks", "modul": "rra.preprocess"},
        {"no": 3, "nama": "Komponen Model (TF-IDF + SVM linear)", "modul": "rra.models"},
        {"no": 4, "nama": "Modul Keputusan", "modul": "rra.decision, rra.analysis"},
        {"no": 5, "nama": "Penyajian: 5a API FastAPI, 5b klien React, CLI",
         "modul": "rra.api, rra.services, frontend/, rra.cli"},
    ]
    kontrak = []
    for nama, obj in vars(contracts).items():
        if dataclasses.is_dataclass(obj) and isinstance(obj, type):
            kontrak.append({"nama": nama, "bidang": [
                {"nama": f.name, "tipe": str(f.type)} for f in dataclasses.fields(obj)]})
    return {"status": SELESAI, "lapis": lapis, "kontrak": kontrak,
            "aspek": list(contracts.ASPECTS), "bobot": cfg.get("decision.weights")}


def iterasi(cfg: Config) -> dict:
    from rra.iterations import bandingkan, muat_iterasi  # noqa: PLC0415

    daftar = muat_iterasi(_laporan(cfg) / "iterasi")
    if not daftar:
        return _belum('python -m rra.cli evaluate --iterasi 1 --catatan "prototipe awal"', iterasi=[])
    selisih = bandingkan(daftar[0], daftar[-1]) if len(daftar) >= 2 else None
    return {"status": SELESAI, "iterasi": daftar, "selisih": selisih}


def _urai_contoh(baris: list[dict]) -> list[dict]:
    """Ubah kolom JSON ``example_review_ids`` pada baris frasa menjadi daftar."""
    for row in baris:
        try:
            row["example_review_ids"] = json.loads(row.get("example_review_ids") or "[]")
        except (TypeError, ValueError):
            row["example_review_ids"] = []
    return baris


def hasil(cfg: Config, run_id: int | None = None) -> dict | None:
    """``None`` bila ``run_id`` diminta tetapi tidak ada (API menjawab 404)."""
    gudang = _gudang(cfg)
    run = gudang.load_run(run_id) if run_id is not None else _run_terakhir(cfg, gudang)
    if run is None:
        if run_id is not None and gudang.latest_run_id() is not None:
            return None
        return _belum(LANGKAH_ANALISIS, prioritas=[], frasa=[], rekomendasi=[])
    nomor = run["run_id"]
    frasa = _urai_contoh(gudang.load_phrases(nomor))
    return {"status": SELESAI,
            "peringatan": [PERINGATAN_CONTOH] if _data_contoh(cfg) else [],
            "run": {k: run[k] for k in ("run_id", "created_at", "model_name", "n_reviews",
                                        "weights", "timings")},
            "prioritas": gudang.load_priorities(nomor), "frasa": frasa,
            "rekomendasi": gudang.load_recommendations(nomor)}


def analisis(cfg: Config) -> int:
    """Latih, analisis, dan simpan satu hasil baru; kembalikan nomornya."""
    from rra.pipeline import Pipeline  # noqa: PLC0415

    pipeline = Pipeline(cfg)
    return simpan(cfg, pipeline, pipeline.run())


def simpan(cfg: Config, pipeline: Any, keluaran: Any) -> int:
    """Simpan hasil gabungan, prediksi, dan hasil per restoran; kembalikan nomornya."""
    from rra.decision.per_restoran import keputusan_per_restoran  # noqa: PLC0415
    from rra.decision.severity import severity_map  # noqa: PLC0415

    if keluaran.decision is None:
        raise RuntimeError("Pipeline tidak menghasilkan modul keputusan.")
    gudang = _gudang(cfg)
    ulasan = pipeline.load_reviews()
    konfigurasi = cfg.as_dict()
    # asal label ikut tersimpan agar setiap angka dapat ditelusuri ke data latihnya
    konfigurasi["labels"] = {**(konfigurasi.get("labels") or {}),
                             "sumber": str(cfg.get("labels.sumber", "final")),
                             "n_terpakai": int(keluaran.n_labels)}
    run_id = gudang.save_run(model_name=keluaran.model_name, decision=keluaran.decision,
                             severities=severity_map(ulasan), reviews=ulasan,
                             timings=keluaran.timings, config=konfigurasi)
    gudang.save_predictions(run_id, keluaran.predictions)
    bersih = keluaran.clean_reviews
    gudang.save_restaurant_priorities(run_id, keputusan_per_restoran(
        pipeline.decision_module, ulasan, keluaran.predictions,
        clean_text={c.review_id: c.text_clean for c in bersih},
        clauses={c.review_id: c.clauses for c in bersih}, model_name=keluaran.model_name))
    tulis_temuan(cfg, gudang.load_restaurant_priorities(run_id), keluaran.predictions,
                 klausa={c.review_id: c.clauses for c in bersih}, model=keluaran.model_info)
    return run_id


def tulis_temuan(cfg: Config, per_restoran: list[dict], prediksi: Any, *,
                 klausa: dict | None = None, model: dict | None = None) -> Path:
    """Tulis ``reports/temuan_bab4.json``: angka data yang dijanjikan proposal untuk Bab IV.

    Korelasi Volume-Keragaman (subbab 2.7), ulasan tanpa aspek pada anotasi dan
    klasifikasi (subbab 3.1.3), keluhan pada ulasan bintang 3-5 (subbab 1.1), jumlah
    fitur TF-IDF (subbab 2.5), proporsi aspek tanpa klausa penanda (subbab 2.6), dan
    pemeriksaan leksikon terhadap data berlabel (subbab 2.4).
    """
    import pandas as pd  # noqa: PLC0415

    from rra.analysis import temuan  # noqa: PLC0415

    referensi = cfg.path("paths.reference")
    isi: dict[str, Any] = {
        "korelasi_volume_keragaman": temuan.korelasi_volume_keragaman(per_restoran),
        "tanpa_aspek_klasifikasi": temuan.tanpa_aspek_klasifikasi(prediksi),
        "tanpa_aspek_anotasi": None, "keluhan_bintang_3_5": None,
        "jumlah_fitur_tfidf": (model or {}).get("jumlah_fitur"),
        "proporsi_tanpa_klausa_penanda": (model or {}).get("proporsi_fallback"),
        "leksikon": None,
    }
    anotasi = referensi / "anotator_1.csv"
    if anotasi.exists():
        frame = pd.read_csv(anotasi, dtype=str).fillna("")
        if {"review_id", "aspect"} <= set(frame.columns):
            isi["tanpa_aspek_anotasi"] = temuan.tanpa_aspek_anotasi(frame)
    label = cfg.path("labels.file") if "labels.file" in cfg else referensi / "labels.csv"
    ulasan = cfg.path("paths.reviews_file")
    if label.exists() and ulasan.exists():
        isi["keluhan_bintang_3_5"] = temuan.keluhan_bintang_3_5(
            pd.read_csv(label, dtype=str).fillna(""), pd.read_csv(ulasan, dtype={"review_id": str}))
    if label.exists() and klausa is not None:
        from rra.analysis.leksikon import periksa_leksikon  # noqa: PLC0415
        from rra.io_layer.loader import load_training_examples  # noqa: PLC0415

        isi["leksikon"] = periksa_leksikon(load_training_examples(label), klausa)
    laporan = cfg.path("paths.reports")
    laporan.mkdir(parents=True, exist_ok=True)
    target = laporan / "temuan_bab4.json"
    target.write_text(json.dumps(isi, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def _restoran_terdaftar(cfg: Config) -> dict[str, dict]:
    """Nama restoran → baris ``config/restaurants.csv`` (kode, kota, kategori)."""
    import csv  # noqa: PLC0415

    daftar = cfg.root / "config" / "restaurants.csv"
    if not daftar.exists():
        return {}
    with daftar.open(encoding="utf-8", newline="") as handle:
        return {row["nama"]: row for row in csv.DictReader(handle) if row.get("nama")}


def _id_restoran(kode: str | None, nama: str) -> str:
    return kode or re.sub(r"[^a-z0-9]+", "-", nama.lower()).strip("-")


def prioritas_restoran(cfg: Config, id_restoran: str | None = None) -> dict | None:
    """Peringkat, frasa keluhan, dan rekomendasi per restoran dari hasil terakhir.

    Selalu menyertakan asal label dan peringatan, agar angka yang bukan dari
    label final atau dari data contoh tidak terbaca sebagai hasil Bab IV.
    ``None`` bila ``id_restoran`` diminta tetapi tidak ada (API menjawab 404).
    """
    langkah = LANGKAH_ANALISIS
    gudang = _gudang(cfg)
    run = _run_terakhir(cfg, gudang)
    baris = gudang.load_restaurant_priorities(run["run_id"]) if run else []
    if not baris:
        return None if id_restoran is not None else _belum(langkah, restoran=[], peringatan=[])

    label = (run.get("config") or {}).get("labels") or {}
    sumber = str(label.get("sumber", "tidak_diketahui"))
    n_label = label.get("n_terpakai")
    data_contoh = _data_contoh(cfg)
    peringatan = []
    if sumber != "final":
        peringatan.append("Asal label hasil ini tidak tercatat; jalankan ulang analisis.")
    if data_contoh:
        peringatan.append(PERINGATAN_CONTOH)

    terdaftar = _restoran_terdaftar(cfg)
    per: dict[str, dict] = {}
    for row in baris:
        nama = row["restaurant"]
        if nama not in per:
            info = terdaftar.get(nama, {})
            kode = info.get("kode") or None
            per[nama] = {"id": _id_restoran(kode, nama), "kode": kode, "nama": nama,
                         "kota": info.get("kota", ""), "kategori": info.get("kategori", ""),
                         "n_ulasan": int(row["n_reviews"]), "prioritas": [],
                         "frasa": [], "rekomendasi": []}
        per[nama]["prioritas"].append(row)
    for row in _urai_contoh(gudang.load_phrases(run["run_id"], per_restoran=True)):
        per[row["restaurant"]]["frasa"].append(row)
    for row in gudang.load_recommendations(run["run_id"], per_restoran=True):
        per[row["restaurant"]]["rekomendasi"].append(row)
    restoran = sorted(per.values(), key=lambda r: (r["kode"] or "~", r["nama"]))
    if id_restoran is not None:
        restoran = [r for r in restoran if r["id"] == id_restoran]
        if not restoran:
            return None
    return {"status": SELESAI, "langkah": None,
            "run": {k: run[k] for k in ("run_id", "created_at", "model_name", "n_reviews", "weights")},
            "sumber_label": sumber, "n_label": n_label, "data_contoh": data_contoh,
            "peringatan": peringatan, "restoran": restoran}


def sensitivitas(cfg: Config) -> dict:
    baris = _json(_laporan(cfg) / "sensitivitas.json")
    if baris is None:
        return _belum("python -m rra.cli sensitivity --out reports/sensitivitas.json", skenario=[])
    gabungan, restoran = baris["gabungan"], baris.get("per_restoran") or {}
    return {"status": SELESAI, "skenario": gabungan,
            "peringkat_1_stabil": all(r["peringkat_1_sama"] for r in gabungan),
            "per_restoran": [
                {"nama": nama, "n_skenario": len(isi),
                 "peringkat_1_sama": sum(r["peringkat_1_sama"] for r in isi),
                 "tau_terendah": min(r["tau_kendall"] for r in isi)}
                for nama, isi in sorted(restoran.items())]}


def pengujian(cfg: Config) -> dict:
    junit = _junit(cfg)
    benchmark = _json(_laporan(cfg) / "benchmark.json")
    katalog = _katalog(cfg)
    per_tingkat: dict[str, dict[str, int]] = {}
    for c in katalog.kasus:
        if c["jenis"] != "otomatis":
            continue
        hasil_kasus = (junit or {}).get("per_kasus", {}).get(c["kode"], "belum_dijalankan")
        per_tingkat.setdefault(c["tingkat"], Counter())[hasil_kasus] += 1
    return {"status": SELESAI if junit else BELUM,
            "langkah": "python -m pytest tests --junitxml=reports/pytest.xml ; "
                       "python -m rra.cli benchmark --repeat 5",
            "junit": junit, "per_tingkat": {k: dict(v) for k, v in per_tingkat.items()},
            "benchmark": benchmark}


def pakar(cfg: Config) -> dict:
    laporan = _json(_laporan(cfg) / "uji_pakar.json")
    if laporan is None:
        return _belum("isi data/reference/urutan_pakar.csv lalu python scripts/uji_pakar.py")
    return {"status": SELESAI, **laporan}


def hipotesis(cfg: Config) -> dict:
    from rra.analysis.hypotheses import prasyarat_rm3, uji_h1, uji_h2, uji_h3  # noqa: PLC0415

    from rra.iterations import muat_iterasi  # noqa: PLC0415

    katalog = _katalog(cfg)
    junit = _junit(cfg)
    laporan = _laporan(cfg)
    benchmark = _json(laporan / "benchmark.json")
    pakar_laporan = _json(laporan / "uji_pakar.json")
    prasyarat = prasyarat_rm3(_json(laporan / "kappa.json"), muat_iterasi(laporan / "iterasi"))
    return {"status": SELESAI, "hipotesis": [
        uji_h1(katalog, junit),
        uji_h2(benchmark, junit, katalog, _json(laporan / "coverage.json"),
               _json(laporan / "mutation.json")),
        *uji_h3(pakar_laporan, prasyarat)]}
