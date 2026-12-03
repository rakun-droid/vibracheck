"""Klasifikasi tingkat getaran menurut ISO 10816 / ISO 20816.

Ambang yang dipakai adalah zona untuk mesin kelas II (keluaran sekitar
15–300 kW, rangka kaku) — kelompok yang paling umum di bengkel/pabrik kecil.

Zona:
  A  : getaran baik — mesin baru diadakan di sini
  B  : tanpa batasan — boleh jalan terus
  C  : memuaskan untuk penggunaan jangka pendek saja; sebaiknya diperbaiki
  D  : getaran cukup untuk merusak mesin — STOP/perbaiki

Nilai dipakai adalah RMS kecepatan getaran (mm/s) di pita 10 Hz – 1 kHz,
sesuai cara praktisi mengukur.
"""

from __future__ import annotations

# (batas atas, label zona)
ZONES: tuple[tuple[float, str], ...] = (
    (1.12, "A"),
    (1.80, "B"),
    (2.80, "C"),
    (4.50, "D"),
)

WARNINGS: dict[str, str] = {
    "A": "Bagus — getaran rendah, mesin dalam kondisi baik.",
    "B": "Aman — boleh dioperasikan terus.",
    "C": "Waspada — cocok untuk sementara; sebaiknya diperiksa.",
    "D": "Bahaya — getaran sudah cukup merusak mesin. Periksa segera!",
}


def zone(rms_velocity_mm_s: float) -> str:
    """Kembalikan 'A' / 'B' / 'C' / 'D' berdasarkan RMS kecepatan getaran."""
    v = float(rms_velocity_mm_s)
    v = 0.0 if v < 0 else v
    for limit, letter in ZONES:
        if v <= limit:
            return letter
    return "D"


def severity_label(rms_velocity_mm_s: float) -> str:
    """Kembalikan 'bagus' / 'aman' / 'waspada' / 'bahaya'."""
    return WARNINGS[zone(rms_velocity_mm_s)]


def iso_summary(rms_velocity_mm_s: float) -> dict[str, object]:
    """Baris siap tampil: zona + angka + saran perbaikan."""
    z = zone(rms_velocity_mm_s)
    return {
        "rms_velocity_mm_s": round(float(rms_velocity_mm_s), 3),
        "iso_zone": z,
        "saran": WARNINGS[z],
        "iso_reference": "ISO 10816 / ISO 20816, mesin kelas II (15–300 kW)",
    }


def ruler() -> str:
    """Ruler ASCII supaya guru/pelatih bisa membaca ambang dengan cepat."""
    return (
        "RMS kecepatan getaran (mm/s)  |  Zona  |  Arti\n"
        "──────────────────────────────┼────────┼──────────────────────────────\n"
        "        ≤ 1.12                |   A    |  bagus (mesin baru)\n"
        "        ≤ 1.80                |   B    |  aman, jalan terus\n"
        "        ≤ 2.80                |   C    |  waspada, periksa\n"
        "        ≤ 4.50                |   D    |  bahaya, stop/perbaiki\n"
        "            > 4.50            |   D    |  merusak mesin"
    )