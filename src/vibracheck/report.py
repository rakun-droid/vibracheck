"""Laporan: tampilan terminal + file untuk guru pembimbing PKL.

Format CSV dipilih karena bisa langsung dibuka di Excel/LibreOffice
sebuah spreadsheet biasa
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from .detect import Reading


def console_header(title: str, subtitle: str = "") -> str:
    bar = "=" * 74
    return f"{bar}\n {title}\n {subtitle or ''}\n{bar}"


def reading_lines(readings: list[Reading]) -> str:
    return "\n".join(r.line() for r in readings)


def verdict(readings: list[Reading]) -> str:
    bad = [r for r in readings if not r.is_healthy]
    if not bad:
        return "✅ Kesimpulan: mesin dalam kondisi SEHAT pada jendela pengamatan ini."
    # zona terburuk = yang hurufnya paling jauh (D index 3), tie-break RMS terbesar
    worst = max(bad, key=lambda r: ("ABCD".index(r.iso_zone), r.rms_velocity_mm_s))
    return (
        f"⚠️  Kesimpulan: {len(bad)} dari {len(readings)} jendela menunjukkan masalah.\n"
        f"   Kemungkinan terburuk: '{worst.fault}' (keyakinan {worst.confidence:.0%}), "
        f"zona ISO {worst.iso_zone}, RMS {worst.rms_velocity_mm_s:.2f} mm/s."
    )


def to_csv(readings: list[Reading], path: str | Path) -> Path:
    """Tulis hasil ke CSV untuk dilampirkan ke laporan PKL."""
    path = Path(path)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["waktu", "status", "jenis_kerusakan", "keyakinan", "rms_mm_s", "iso_zone", "catatan"])
        for r in readings:
            w.writerow(
                [
                    datetime.fromtimestamp(r.timestamp).isoformat(timespec="seconds"),
                    r.status,
                    r.fault,
                    f"{r.confidence:.3f}",
                    f"{r.rms_velocity_mm_s:.3f}",
                    r.iso_zone,
                    " | ".join(r.notes),
                ]
            )
    return path


def to_markdown(readings: list[Reading], title: str = "Laporan Pemantauan Getaran Mesin") -> str:
    """Laporan 1 halaman siap print/dibawa ke PKL."""
    lines = [f"# {title}", "", f"Waktu: {datetime.now():%Y-%m-%d %H:%M}", ""]
    rms_vals = [r.rms_velocity_mm_s for r in readings]
    lines += [
        "## Ringkasan",
        "",
        f"- Jendela diukur: **{len(readings)}**",
        f"- RMS kecepatan getaran tertinggi: **{max(rms_vals):.2f} mm/s**",
        f"- RMS kecepatan getaran terkecil: **{min(rms_vals):.2f} mm/s**",
        f"- Jendela sehat: **{sum(1 for r in readings if r.is_healthy)}/{len(readings)}**",
        "",
        verdict(readings),
        "",
        "## Tabel",
        "",
        "| Waktu | Status | Kerusakan | Keyakinan | RMS (mm/s) | Zona ISO |",
        "|---|---|---|---|---|---|",
    ]
    for r in readings:
        lines.append(
            f"| {datetime.fromtimestamp(r.timestamp):%H:%M:%S} | {r.status} | {r.fault} "
            f"| {r.confidence:.0%} | {r.rms_velocity_mm_s:.2f} | {r.iso_zone} |"
        )
    lines += ["", "## Catatan diagnosa", ""]
    seen: set[str] = set()
    for r in readings:
        for n in r.notes:
            if n not in seen:
                seen.add(n)
                lines.append(f"- {n}")
    lines += ["", "### Standar", "", "Klasifikasi tingkat mengikuti ISO 10816 / ISO 20816 untuk mesin kelas II.", ""]
    return "\n".join(lines)