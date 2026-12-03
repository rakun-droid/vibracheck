"""Status praktis — "lampu lalu lintas", bukan zona ISO.

Dibuat supaya orang yang tidak hafal teori bisa langsung pakai:

  🟢 HIJAU    : mesin sehat, jalan terus
  🟡 KUNING   : ada perubahan, perhatikan & ukur lagi besok
  🔴 MERAH    : kemungkinan bermasalah, lapor ke guru/pembimbing

Ambang dipilih dari angka praktik yang mudah diingat:
  di bawah 1.8 mm/s   → hijau
  1.8 sampai 2.8 mm/s → kuning
  di atas 2.8 mm/s    → merah

Ambang yang lebih presisi (ISO 10816) tetap tersedia di iso10816.py —
modul ini gaya "lapangan" untuk dipakai cepat.
"""

from __future__ import annotations

HIJAU, KUNING, MERAH = "HIJAU", "KUNING", "MERAH"
SIMPLE_THRESHOLDS = (1.8, 2.8)


def status_praktis(rms_mm_s: float) -> str:
    v = float(rms_mm_s)
    v = 0.0 if v < 0 else v
    if v < SIMPLE_THRESHOLDS[0]:
        return HIJAU
    if v <= SIMPLE_THRESHOLDS[1]:
        return KUNING
    return MERAH


def lamp(status: str) -> str:
    return {HIJAU: "🟢", KUNING: "🟡", MERAH: "🔴"}[status]


def pesan(status: str) -> str:
    return {
        HIJAU: "Mesin sehat — boleh dipakai seperti biasa.",
        KUNING: "Mulai berubah — ukur lagi besok/waktu lain. Kalau naik terus, lapor.",
        MERAH: "Kemungkinan ada masalah — LAPOR ke guru pembimbing sebelum mesin dipakai.",
    }[status]


def baris(rms_mm_s: float, fault: str = "", konf: float = 0.0) -> str:
    """Satu baris siap baca: 🟢 HIJAU | 1.23 mm/s | normal (95%)"""
    s = status_praktis(rms_mm_s)
    tail = f" | {fault} ({konf:.0%})" if fault else ""
    return f"{lamp(s)} {s:<6} | {rms_mm_s:5.2f} mm/s{tail}"


def legenda() -> str:
    return (
        "  🟢 HIJAU  di bawah 1.8 mm/s   → mesin sehat\n"
        "  🟡 KUNING 1.8 – 2.8 mm/s     → perhatikan, ukur ulang\n"
        "  🔴 MERAH  di atas 2.8 mm/s    → lapor ke pembimbing"
    )