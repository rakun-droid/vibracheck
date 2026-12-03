"""Generator laporan PKL dari catatan harian.

Di PKL, nilai laporan seringkali bukan cuma dari hasil kerja, tapi dari
**kerapian catatan**. Modul ini membaca `~/.local/share/vibracheck/catatan.log`
yang otomatis terisi oleh perintah `rekam`/`bandingkan`, lalu menjadikan
dokumen markdown yang bisa langsung dibuka di Word/Google Docs.

Keluaran:
  - judul laporan, nama mesin, rentang tanggal
  - tabel hasil ukur (tanggal | mesin | RMS | status)
  - halaman checklist perbaikan untuk mesin bermasalah
  - kesimpulan otomatis (apa yang harus dikerjakan berikutnya)

Semua berbahasa Indonesia dan bisa dicetak dan diajarkan ke pembimbing.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .baseline import DIR, FILE, load
from .lampu import SIMPLE_THRESHOLDS, status_praktis
from .perbaikan import CHECKLISTS

# baris log format: "YYYY-MM-DD HH:MM | nama mesin | isi catatan"
_LOG_LINE = re.compile(r"^(?P<waktu>[\d\- :]+) \| (?P<mesin>[^|]+) \| (?P<isi>.*)$")
_UKUR = re.compile(
    r"^(?P<jenis>UKUR|REKAM)( baseline)?\s+(?P<rms>[\d.,]+)\s+mm/s", re.I
)

# karakter pengisi status di Markdown
_STATUS_LABEL = {"HIJAU": "🟢 HIJAU", "KUNING": "🟡 KUNING", "MERAH": "🔴 MERAH"}


@dataclass
class Catatan:
    waktu: str
    mesin: str
    isi: str

    @property
    def jenis(self) -> str:
        m = _UKUR.match(self.isi)
        return m.group("jenis").upper() if m else ""

    @property
    def rms(self) -> float | None:
        m = _UKUR.match(self.isi)
        return float(m.group("rms").replace(",", ".")) if m else None


def baca_log(path: Path | str | None = None) -> list[Catatan]:
    p = Path(path) if path else DIR / "catatan.log"
    if not p.exists():
        return []
    out = []
    for raw in p.read_text(encoding="utf-8", errors="replace").splitlines():
        m = _LOG_LINE.match(raw.strip())
        if m:
            out.append(Catatan(m.group("waktu").strip(), m.group("mesin").strip(), m.group("isi").strip()))
    return out


def _tabel(rows: list[Catatan]) -> list[str]:
    if not rows:
        return ["_(belum ada data — jalankan `rekam` dan `bandingkan` dulu)_", ""]
    head = [
        "| Tanggal | Mesin | RMS (mm/s) | Status | Catatan |",
        "|---|---|---|---|---|",
    ]
    for c in rows:
        rms = f"{c.rms:.2f}" if c.rms is not None else "—"
        status = _STATUS_LABEL[status_praktis(c.rms)] if c.rms is not None else "—"
        head.append(f"| {c.waktu[:16]} | {c.mesin} | {rms} | {status} | {c.isi} |")
    head.append("")
    return head


def _dedupe_mesin(rows: list[Catatan]) -> list[str]:
    seen, out = set(), []
    for c in rows:
        k = c.mesin.lower()
        if k not in seen:
            seen.add(k)
            out.append(c.mesin)
    return out


def buat_laporan(
    judul: str = "Laporan Praktik Kerja Lapangan",
    siswa: str = "(nama siswa)",
    sekolah: str = "(nama sekolah)",
    pembimbing: str = "(nama pembimbing)",
    periode: str | None = None,
    rows: list[Catatan] | None = None,
) -> str:
    """Bangun laporan markdown lengkap dari catatan harian."""
    rows = rows if rows is not None else baca_log()
    mesin_list = _dedupe_mesin(rows)
    if periode is None:
        if rows:
            dates = sorted({c.waktu[:10] for c in rows})
            periode = f"{dates[0]} s.d. {dates[-1]}"
        else:
            periode = datetime.now().strftime("%Y-%m-%d")

    out = [
        f"# {judul}", "",
        f"**Nama siswa** : {siswa}  ",
        f"**Sekolah**    : {sekolah}  ",
        f"**Pembimbing** : {pembimbing}  ",
        f"**Periode**    : {periode}  ",
        "", "---", "",
        "## 1. Pendahuluan", "",
        "Laporan ini dibuat menggunakan alat bantu pemantauan getaran mesin "
        "(VibraCheck). Selama PKL, getaran beberapa mesin di bengkel diukur "
        "secara rutin untuk mengetahui kondisi mesin, mendeteksi dini "
        "kerusakan, dan mencatat perbaikannya.", "",
        "Metode pengukuran:", "",
        "- Ukuran getaran dinyatakan sebagai **kecepatan getaran RMS (mm/s)**.",
        "- Ambang praktis: 🟢 di bawah {:.1f} mm/s, 🟡 {:.1f}–{:.1f} mm/s, "
        "🔴 di atas {:.1f} mm/s.".format(
            SIMPLE_THRESHOLDS[0], SIMPLE_THRESHOLDS[0], SIMPLE_THRESHOLDS[1], SIMPLE_THRESHOLDS[1]),
        "- Setiap mesin diukur saat pertama kali dikenali (baseline), lalu "
        "dibandingkan pada pengukuran berikutnya.",
        "", "## 2. Data Pengukuran", "",
    ]

    out += _tabel(rows)

    # Ringkasan per mesin: berapa kali diukur, kondisi terakhir.
    out += ["## 3. Ringkasan per Mesin", ""]
    for nama in mesin_list:
        baris_m = [c for c in rows if c.mesin == nama]
        nilai = [c.rms for c in baris_m if c.rms is not None]
        base = load(nama)
        status_akhir = _STATUS_LABEL[status_praktis(nilai[-1])] if nilai else "—"
        naik = ""
        if nilai and base and base.rms_mm_s > 0 and len(nilai) > 1:
            rasio = nilai[-1] / base.rms_mm_s
            if rasio >= 1.5:
                naik = " (memburuk vs baseline)"
            elif rasio >= 1.3:
                naik = " (mulai naik vs baseline)"
            elif rasio <= 0.8:
                naik = " (membaik vs baseline)"
            else:
                naik = " (stabil vs baseline)"
        out.append(f"### {nama}")
        out.append("")
        if nilai:
            out.append(f"- Jumlah pengukuran: {len(nilai)}")
            out.append(f"- RMS terakhir: {nilai[-1]:.2f} mm/s → **{status_akhir}**{naik}")
            if base is not None:
                out.append(f"- Baseline saat direkam: {base.rms_mm_s:.2f} mm/s "
                           f"({base.fault}, {base.waktu[:16]})")
        else:
            out.append("- Belum ada angka pengukuran tersimpan.")
        out.append("")

    # Bagian perbaikan hanya untuk mesin dengan kondisi terburuk.
    if rows:
        out += ["## 4. Tindakan yang Dilakukan", ""]
        buruk = [c for c in rows if c.rms is not None and status_praktis(c.rms) == "MERAH"]
        if buruk:
            out.append("Mesin dengan kondisi 🔴 MERAH pada rentang laporan:")
            for nama in _dedupe_mesin(buruk):
                out.append(f"### {nama}")
                out.append("")
                for i, s in enumerate(CHECKLISTS.get("looseness", []), 1):
                    out.append(f"{i}. {s}")
                out.append("")
                out.append("> Ditambah imbauan umum: kalau setelah langkah di atas "
                           "getaran masih besar, mesin dilaporkan ke pembimbing "
                           "untuk penanganan lebih lanjut.")
                out.append("")
        else:
            out.append("Selama periode ini tidak ada mesin yang masuk status "
                       "MERAH, sehingga tidak ada pembongkaran/perbaikan besar "
                       "yang dilakukan. Pemeliharaan terbatas pada pembersihan, "
                       "pengecekan baut, dan penambahan pelumas sesuai jadwal.")

    out += [
        "## 5. Kesimpulan", "",
        f"Pada periode {periode}, sebanyak {len(mesin_list)} mesin dipantau "
        f"dengan total {len(rows)} catatan pengukuran. Berdasarkan ambang "
        f"praktis di atas, mesin yang membutuhkan perhatian segera adalah "
        "yang berstatus 🔴 MERAH atau yang getarannya naik lebih dari 30% "
        "dari baseline.", "",
        "Alat pemantauan ini membantu PR saya mengenali kondisi mesin dari "
        "angka yang objektif, bukan hanya perasaan 'agak berisik'. "
        "Ke depan, pengukuran akan terus direkam harian agar riwayat "
        "setiap mesin tersimpan lengkap.", "", "---", "",
        f"*(Laporan dibuat otomatis oleh VibraCheck — {datetime.now():%Y-%m-%d %H:%M})*", "",
    ]
    return "\n".join(out)


def simpan_laporan(
    path: str | Path | None = None,
    siswa: str = "(nama siswa)",
    sekolah: str = "(nama sekolah)",
    pembimbing: str = "(nama pembimbing)",
    judul: str = "Laporan Praktik Kerja Lapangan",
    rows: list[Catatan] | None = None,
) -> Path:
    """Tulis laporan ke berkas dan kembalikan lokasinya."""
    md = buat_laporan(judul=judul, siswa=siswa, sekolah=sekolah,
                      pembimbing=pembimbing, rows=rows)
    p = Path(path) if path else Path("laporan-pkl.md")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(md, encoding="utf-8")
    return p


def isi_log_demo() -> list[Catatan]:
    """Data contoh — dipakai untuk tes dan untuk `python -m vibracheck laporan --contoh`."""
    return [
        Catatan("2026-11-03 08:10", "Mesin Bubut 1", "REKAM baseline 0.67 mm/s (normal)"),
        Catatan("2026-11-04 08:05", "Mesin Bubut 1", "UKUR 0.71 mm/s vs 0.67 → stabil"),
        Catatan("2026-11-10 08:15", "Mesin Bubut 1", "UKUR 1.24 mm/s vs 0.67 → perhatikan"),
        Catatan("2026-11-17 08:12", "Mesin Bubut 1", "UKUR 2.93 mm/s vs 0.67 → buruk"),
        Catatan("2026-11-05 09:00", "Kompresor A", "REKAM baseline 1.10 mm/s (normal)"),
        Catatan("2026-11-12 09:05", "Kompresor A", "UKUR 1.02 mm/s vs 1.10 → stabil"),
    ]