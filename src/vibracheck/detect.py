"""Deteksi: sambungkan sinyal → fitur → model → ISO → laporan.

Modul ini juga yang dipakai `python -m vibracheck demo` — semuanya jalan
tanpa hardware lewat data simulasi.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from .features import extract
from .iso10816 import iso_summary, zone
from .model import VibrationModel
from .simulate import FAULTS


@dataclass
class Reading:
    fault: str
    confidence: float
    rms_velocity_mm_s: float
    iso_zone: str
    notes: list[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)

    @property
    def is_healthy(self) -> bool:
        return self.fault == "normal" and self.iso_zone in ("A", "B")

    @property
    def status(self) -> str:
        """Tiga tingkat supaya laporan tidak berlebihan.

        SEHAT        : getaran rendah DAN model bilang normal
        PERLU DICEK  : salah satu sinyal bertentangan — mis. model curiga rusak
                       tapi RMS masih zona A/B (getaran masih kecil). Jujur:
                       ini bukan "mesin rusak", tapi pantau.
        BERMASALAH   : model curiga rusak DAN/ATAU zona ISO C/D
        """
        if self.fault == "normal" and self.iso_zone in ("A", "B"):
            return "SEHAT"
        if self.iso_zone in ("A", "B") and self.fault != "normal":
            return "PERLU DICEK"
        if self.iso_zone in ("C",) and self.fault == "normal":
            return "PERLU DICEK"
        return "BERMASALAH"

    def line(self) -> str:
        tanda = "OK" if self.is_healthy else "!"
        return (
            f"[{self.iso_zone} {tanda}] "
            f"{self.status:<10} | {self.fault:<13} ({self.confidence:5.1%}) | "
            f"RMS {self.rms_velocity_mm_s:5.2f} mm/s"
        )


# --- kebijakan jujur model ---------------------------------------------------
# Model Gaussian NB SELALU memilih kelas terbaik dari yang pernah dilatih.
# Kalau mesin mengalami kerusakan yang belum pernah direkam, dia tetap akan
# menyebut nama kelas lain dengan percaya diri — itu menyesatkan. Karena itu
# ada ambang: kalau getaran "jauh" dari semua kelas yang dilatih, alat bilang
# TIDAK DIKENAL dan mengajak merekam kondisi itu, bukan mengarang.
#
# 25 dipilih dari percobaan: kelas yang dilatih berjarak 5–11, sedangkan
# kerusakan yang belum pernah dilihat jaraknya 39.
AMBANG_JARAK = 25.0

TIDAK_DIKENAL = "tidak-dikenal"


def analyze(
    signal: np.ndarray,
    fs: float,
    model: VibrationModel | None = None,
    rpm: float | None = None,
) -> Reading:
    """Analisa satu jendela sinyal."""
    feats = extract(signal, fs, rpm)
    summary = iso_summary(feats["rms_velocity_mm_s"])
    notes = VibrationModel.rule_based_diagnosis(feats)
    if model is None:
        # tanpa model, pakai ISO saja
        fault = "normal" if zone(feats["rms_velocity_mm_s"]) in ("A", "B") else "unknown"
        return Reading(fault, 0.0, float(feats["rms_velocity_mm_s"]), summary["iso_zone"], notes)  # type: ignore[arg-type]
    res = model.predict(signal, fs, rpm)
    fault = str(res["fault"])
    conf = float(res["confidence"])  # type: ignore[arg-type]
    jarak = float(res.get("jarak", 0.0) or 0.0)

    if jarak > AMBANG_JARAK:
        # jujur: getaran ini tidak mirip rekaman mana pun yang dilatih
        fault = TIDAK_DIKENAL
        notes = [
            f"getaran ini jaraknya {jarak:.0f} dari semua kondisi yang dilatih "
            f"(ambang {AMBANG_JARAK:.0f}) — belum pernah direkam"
        ] + notes
    elif conf < 0.75 and res.get("runner_up"):
        notes = [
            f"model ragu antara '{fault}' dan '{res['runner_up']}' "
            f"(keyakinan {conf:.0%}) — butuh rekaman lagi untuk memisahkan"
        ] + notes

    return Reading(
        fault, conf, float(feats["rms_velocity_mm_s"]),
        summary["iso_zone"], notes,  # type: ignore[arg-type]
    )


def build_model(n_per_fault: int = 60, fs: float = 2000.0, rpm: float = 1500.0, seed: int = 7) -> VibrationModel:
    """Latih model dari data simulasi. Ini yang dipakai demo & tes."""
    from .simulate import dataset

    rows = dataset(n_per_fault=n_per_fault, duration_s=1.0, fs=fs, rpm=rpm, seed=seed)
    signals = [r["signal"] for r in rows]
    labels = [r["fault"] for r in rows]
    m = VibrationModel()
    m.fit(signals, labels, fs, rpm)
    return m