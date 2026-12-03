"""Baseline: simpan ukuran awal, lalu bandingkan ukuran berikutnya.

Ini inti cara kerja praktis di bengkel — bukan "apakah getaran besar?"
tetapi **"apakah getaran lebih besar dari kemarin?"**

Alur PKL:
  1. `rekam`   → simpan ukuran "baseline" saat mesin baru diperiksa
  2. `bandingkan` → ukur lagi nanti; alat bilang naik berapa kali

Tanpa baseline, angka 2.3 mm/s tidak berarti banyak. Dengan baseline
"kemarin 1.1 mm/s", angka 2.3 mm/s langsung bermakna: mesin memburuk.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

DIR = Path(os.environ.get("VIBRACHECK_HOME", Path.home() / ".local" / "share" / "vibracheck"))
FILE = DIR / "baseline.json"


@dataclass
class Baseline:
    nama_mesin: str
    rms_mm_s: float
    fault: str = "normal"
    rpm: float = 0.0
    fs: float = 2000.0
    waktu: str = ""
    catatan: str = ""

    def __post_init__(self) -> None:
        if not self.waktu:
            self.waktu = datetime.now().isoformat(timespec="seconds")


def _load_all() -> dict[str, dict]:
    if not FILE.exists():
        return {}
    return json.loads(FILE.read_text(encoding="utf-8"))


def _save_all(data: dict[str, dict]) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def save(b: Baseline) -> Path:
    """Simpan (atau timpa) baseline untuk satu mesin."""
    data = _load_all()
    data[b.nama_mesin.strip().lower()] = asdict(b)
    _save_all(data)
    return FILE


def load(nama: str) -> Baseline | None:
    row = _load_all().get(nama.strip().lower())
    return Baseline(**row) if row else None


def list_all() -> list[str]:
    return sorted(_load_all())


def compare(sekarang_mm_s: float, baseline_mm_s: float) -> dict[str, object]:
    """Bandingkan ukuran sekarang dengan baseline.

    Perubahan di atas 30% praktis komputer alat ukur yang berguna.
    """
    now = float(sekarang_mm_s)
    base = float(baseline_mm_s) if baseline_mm_s else 0.0
    if base <= 0:
        return {
            "baseline_mm_s": 0.0,
            "sekarang_mm_s": round(now, 3),
            "naik_mm_s": round(now, 3),
            "rasio": None,
            "persen": "—",
            "verdict": "tidak-ada-baseline",
            "keterangan": "Belum ada baseline — jalankan 'rekam' dulu.",
        }
    rasio = now / base
    naik = now - base
    if rasio >= 1.5:
        verdict, ket = "buruk", "Getaran NAIK tajam — periksa mesin."
    elif rasio >= 1.3:
        verdict, ket = "perhatikan", "Getaran naik sedikit — ukur lagi besok."
    elif rasio <= 0.8:
        verdict, ket = "membaik", "Getaran lebih tenang dari kemarin."
    else:
        verdict, ket = "stabil", "Tidak ada perubahan berarti."
    return {
        "baseline_mm_s": round(base, 3),
        "sekarang_mm_s": round(now, 3),
        "naik_mm_s": round(naik, 3),
        "rasio": round(rasio, 2),
        "persen": f"{(rasio - 1) * 100:+.0f}%",
        "verdict": verdict,
        "keterangan": ket,
    }


def logbook(nama: str, baris: str) -> Path:
    """Catatan bebas tangan — persis buku log bengkel."""
    p = DIR / "catatan.log"
    DIR.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(f"{datetime.now():%Y-%m-%d %H:%M} | {nama} | {baris}\n")
    return p