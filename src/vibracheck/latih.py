"""Latih model dari rekaman SENDIRI — plus evaluasi yang tidak melebih-lebihan.

Prinsip yang dijaga di sini (supaya kamu tidak percaya diri berlebihan):

1. **Pisahkan REKAMAN, bukan potongan.**
   Dua puluh potongan dari satu rekaman 40 detik itu pada dasarnya data yang
   sama. Kalau 19 dijadikan latih dan 1 dijadikan uji, akurasi akan tampak
   sempurna tanpa alasan. Jadi pemisahan dilakukan per berkas rekaman.

2. **Akurasi dihitung pada rekaman yang TIDAK dipakai latih.**
   Kalau sebuah label cuma punya 1 rekaman, akurasi untuk label itu tidak
   bisa diuji — dan laporan akan bilang jujur "belum bisa diuji".

3. **Kalau data belum cukup, alat menolak.**
   Tidak ada model palsu "pintar" dari 3 sampel.

4. **Hasil akhir dilatih lagi dari SEMUA data**, setelah akurasi terukur.
"""

from __future__ import annotations

import os
from pathlib import Path

DIR = Path(os.environ.get("VIBRACHECK_HOME", Path.home() / ".local" / "share" / "vibracheck"))
MODEL_FILE = DIR / "model.json"


class BelumCukupData(Exception):
    """Data belum memenuhi syarat untuk dilatih."""


def _per_rekaman(S, L, ID):
    """Kelompokkan potongan menurut id rekaman."""
    groups: dict[str, list[int]] = {}
    for i, idd in enumerate(ID):
        groups.setdefault(idd, []).append(i)
    return groups


def _pilih_uji(groups: dict[str, list[int]], labels, ID) -> tuple[set[str], dict[str, str]]:
    """Pilih satu rekaman per label sebagai data uji (kalau label itu punya ≥2)."""
    per_label: dict[str, list[str]] = {}
    for idd in groups:
        lab = labels[groups[idd][0]]
        per_label.setdefault(lab, []).append(idd)
    uji: set[str] = set()
    tidak_bisa_uji: dict[str, str] = {}
    for lab, ids in per_label.items():
        if len(ids) >= 2:
            uji.add(sorted(ids)[-1])
        else:
            tidak_bisa_uji[lab] = "cuma 1 rekaman — tidak bisa diuji terpisah"
    return uji, tidak_bisa_uji


def latih(
    min_sampel: int = 5,
    simpan: bool = True,
    verbose: bool = True,
) -> dict:
    """Latih dari rekaman sendiri. Melempar BelumCukupData kalau syarat tak terpenuhi."""
    import numpy as np

    from .model import VibrationModel
    from .rekaman import dataset, siap_latih, statistik

    stat = statistik()
    if not siap_latih(stat, min_sampel):
        siap = {l: n for l, n in stat.items() if n >= min_sampel}
        raise BelumCukupData(
            "Data belum cukup untuk dilatih.\n"
            f"  label yang sudah cukup ({min_sampel}+ sampel): {', '.join(siap) or 'belum ada'}\n"
            f"  masih kurang data: "
            f"{', '.join(f'{l} ({n})' for l, n in stat.items() if 0 < n < min_sampel) or '—'}\n"
            "Tambah rekaman dulu: python -m vibracheck data tambah berkas.csv --label kondisi"
        )

    S, L, ID = dataset()
    if not S:
        raise BelumCukupData("tidak ada rekaman bisa dibaca — cek `python -m vibracheck data list`")

    groups = _per_rekaman(S, L, ID)
    uji_ids, tanpa_uji = _pilih_uji(groups, L, ID)

    # ---- ukur akurasi dulu, pakai model yang hanya lihat data latih ----
    idx_train = [i for i, idd in enumerate(ID) if idd not in uji_ids]
    idx_uji = [i for i, idd in enumerate(ID) if idd in uji_ids]
    from .rekaman import baca_manifest

    entries = baca_manifest()
    fs = next((r.fs for r in entries if r.fs), 0.0)

    # RPM: tiap mesin bisa beda putaran. Yang penting konsisten antara waktu
    # latih dan waktu pakai — jadi dipakai satu nilai tengah (median).
    rpms = sorted(r.rpm for r in entries if r.rpm and r.rpm > 0)
    rpm = rpms[len(rpms) // 2] if rpms else None

    laporan: dict = {
        "n_potongan": len(S),
        "n_rekaman": len(groups),
        "label": {l: stat.get(l, 0) for l in sorted(stat)},
        "uji_terpisah": bool(idx_uji),
        "label_tanpa_uji": tanpa_uji,
        "akurasi": None,
        "benar": 0,
        "total_uji": 0,
        "salah": [],
    }

    if idx_uji:
        m_uji = VibrationModel()
        m_uji.fit([S[i] for i in idx_train], [L[i] for i in idx_train], fs, rpm)
        benar = total = 0
        salah: list[str] = []
        for i in idx_uji:
            pred = m_uji.predict(S[i], fs, rpm)
            total += 1
            if pred["fault"] == L[i]:
                benar += 1
            else:
                salah.append(f"{L[i]} → ditebak '{pred['fault']}' ({pred['confidence']:.0%})")
        laporan["akurasi"] = round(benar / total, 3) if total else None
        laporan["benar"] = benar
        laporan["total_uji"] = total
        laporan["salah"] = salah
        if verbose:
            print(f"Uji terpisah: {benar}/{total} potongan benar "
                  f"({laporan['akurasi']:.0%}) dari {len(uji_ids)} rekaman yang tidak dipakai latih")
            for s in salah:
                print(f"  · salah: {s}")
    else:
        print("PERINGATAN: semua rekaman dipakai untuk latih — tidak ada yang "
              "bisa diuji terpisah. Angka akurasi di bawah ini optimis.")
        if verbose:
            for lab, alasan in tanpa_uji.items():
                print(f"  · {lab}: {alasan}")

    # ---- model final: dilatih dari SEMUA data ----
    m = VibrationModel()
    m.fit(S, L, fs, rpm)
    laporan["meta"] = dict(m.meta)
    if simpan:
        m.simpan(MODEL_FILE, meta={
            "sumber": "rekaman-sendiri",
            "fs": fs,
            "rpm": rpm,
            "n_sampel": len(S),
            "n_rekaman": len(groups),
            "akurasi": laporan["akurasi"],
            "label": laporan["label"],
        })
        laporan["model_tersimpan"] = str(MODEL_FILE)
    return laporan


def muat_atau_simulasi(fs: float = 2000.0, rpm: float = 1500.0):
    """Pilih model: rekaman sendiri kalau ada, kalau tidak model simulasi.

    Dipakai `analyze` & `bandingkan` supaya begitu user menekan `latih`,
    semua perintah lain langsung pakai modelnya sendiri tanpa opsi tambahan.
    """
    from .detect import build_model
    from .model import VibrationModel

    if MODEL_FILE.exists():
        try:
            return VibrationModel.muat(MODEL_FILE), "rekaman-sendiri"
        except Exception:  # noqa: BLE001  — file rusak, jangan sampai perintah mati
            pass
    return build_model(fs=fs, rpm=rpm), "simulasi"


def info() -> dict:
    """Ringkasan model aktif — buat `python -m vibracheck model`."""
    if not MODEL_FILE.exists():
        return {"ada": False, "keterangan": "belum ada model sendiri — pakai model simulasi"}
    from .model import VibrationModel

    m = VibrationModel.muat(MODEL_FILE)
    return {
        "ada": True,
        "meta": m.meta,
        "kelas": m.classes_,
        "n_fitur": len(m.feature_names),
        "berkas": str(MODEL_FILE),
    }


def hapus_model() -> bool:
    if MODEL_FILE.exists():
        MODEL_FILE.unlink()
        return True
    return False