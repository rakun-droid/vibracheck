"""CLI VibraCheck — `python -m vibracheck <perintah>`."""

from __future__ import annotations

import argparse
import time

import numpy as np

from . import __version__
from .detect import build_model
from .report import reading_lines, to_csv, to_markdown, verdict
from .simulate import FAULTS, simulate


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="vibracheck",
        description="Deteksi dini masalah mesin dari getaran — tanpa hardware pun bisa (mode simulasi).",
    )
    p.add_argument("--version", action="version", version=f"vibracheck {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="contoh pengukuran virtual: mesin sehat lalu rusak")
    d.add_argument("--rpm", type=float, default=1500.0, help="putaran mesin (rev/menit)")
    d.add_argument("--fs", type=float, default=2000.0, help="sample rate sensor (Hz)")
    d.add_argument("--seed", type=int, default=1)

    a = sub.add_parser("analyze", help="analisa sebuah jenis kerusakan tertentu")
    a.add_argument("fault", choices=list(FAULTS))
    a.add_argument("--severity", type=float, default=0.8)
    a.add_argument("--rpm", type=float, default=1500.0)
    a.add_argument("--fs", type=float, default=2000.0)
    a.add_argument("--seed", type=int, default=0)

    w = sub.add_parser("watch", help="aliran terus-menerus (simulasi) + simpan CSV")
    w.add_argument("--windows", type=int, default=10, help="jumlah jendela")
    w.add_argument("--fault", choices=list(FAULTS), default="bearing_fault")
    w.add_argument("--csv", default="hasil_getaran.csv")
    w.add_argument("--md", default="laporan_getaran.md")
    w.add_argument("--rpm", type=float, default=1500.0)
    w.add_argument("--fs", type=float, default=2000.0)

    c = sub.add_parser("coba-semua", help="uji akurasi model pada semua jenis kerusakan")
    c.add_argument("--n", type=int, default=20, help="jumlah uji per jenis")

    t = sub.add_parser("standar", help="tampilkan ambang ISO 10816")

    s = sub.add_parser("sensor", help="baca getaran dari ESP32 lewat serial (butuh hardware)")
    s.add_argument("--port", default="/dev/ttyUSB0", help="port serial, mis. /dev/ttyUSB0 atau COM3")
    s.add_argument("--baud", type=int, default=115200)
    s.add_argument("--fs", type=float, default=1000.0, help="sample rate — harus sama dengan firmware")
    s.add_argument("--rpm", type=float, default=1500.0)
    s.add_argument("--windows", type=int, default=5)
    s.add_argument("--csv", default="hasil_getaran.csv")

    r = sub.add_parser("rekam", help="simpan ukuran AWAL sebuah mesin (baseline)")
    r.add_argument("nama", help="nama mesin, mis. 'Mesin Bubut 1'")
    r.add_argument("--simulasi", choices=list(FAULTS), default="normal",
                   help="pakai data simulasi (buat latihan tanpa sensor)")
    r.add_argument("--severity", type=float, default=0.2)
    r.add_argument("--catatan", default="")
    r.add_argument("--rpm", type=float, default=1500.0)
    r.add_argument("--fs", type=float, default=2000.0)
    r.add_argument("--seed", type=int, default=1, help="biar angka simulasi tetap sama tiap kali direkam")

    b = sub.add_parser("bandingkan", help="bandingkan ukuran SEKARANG dengan baseline")
    b.add_argument("nama", help="nama mesin yang sudah direkam")
    b.add_argument("--simulasi", choices=list(FAULTS), default="normal")
    b.add_argument("--severity", type=float, default=0.6)
    b.add_argument("--rpm", type=float, default=1500.0)
    b.add_argument("--fs", type=float, default=2000.0)
    b.add_argument("--seed", type=int, default=2)

    bs = sub.add_parser("baseline", help="daftar mesin yang sudah punya baseline")

    pf = sub.add_parser("perbaikan", help="langkah fisik yang harus dilakukan (checklist bengkel)")
    pf.add_argument("fault", choices=list(FAULTS), nargs="?", default="looseness",
                    help="dugaan kerusakan (default: kendor — paling sering)")
    pf.add_argument("--status", choices=["HIJAU", "KUNING", "MERAH"], default="MERAH",
                    help="status lampu saat ini (default: MERAH)")
    pf.add_argument("--semua", action="store_true", help="tampilkan semua dugaan kerusakan")

    lp = sub.add_parser("laporan", help="buat laporan PKL (markdown) dari catatan harian")
    lp.add_argument("--siswa", default="(nama siswa)")
    lp.add_argument("--sekolah", default="(nama sekolah)")
    lp.add_argument("--pembimbing", default="(nama pembimbing)")
    lp.add_argument("--judul", default="Laporan Praktik Kerja Lapangan")
    lp.add_argument("--out", default="laporan-pkl.md", help="nama berkas keluaran")
    lp.add_argument("--contoh", action="store_true", help="pakai data contoh (untuk lihat hasilnya)")
    return p


def _model_rpm(rpm: float, fs: float):
    return build_model(n_per_fault=60, fs=fs, rpm=rpm)


def _langkah_berikutnya() -> str:
    """Kalimat bantuan singkat: apa yang harus dilakukan user sekarang."""
    from .lampu import legenda

    return (
        "Cara pakai sehari-hari:\n"
        "  1. python -m vibracheck rekam 'Nama Mesin'      ← simpan ukuran awal\n"
        "  2. python -m vibracheck bandingkan 'Nama Mesin' ← ukur lagi nanti\n"
        "  3. python -m vibracheck baseline                ← lihat semua mesin\n"
        "\n" + legenda()
    )


def _checks(fault: str, status: str = "", indent: str = "  ") -> str:
    """Blok "apa yang harus dilakukan" — selalu muncul setelah setiap analisa."""
    from .perbaikan import tampilkan

    return tampilkan(fault, status, indent=indent)


def _report(model, signal, fs, rpm) -> str:
    from .detect import analyze

    r = analyze(signal, fs, model, rpm)
    return r.line() + "\n   → " + " | ".join(r.notes)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.cmd == "standar":
        from .iso10816 import ruler

        print(ruler())
        return 0

    if args.cmd == "baseline":
        from .baseline import list_all

        datas = list_all()
        if not datas:
            print("Belum ada baseline. Rekam dulu: python -m vibracheck rekam 'Nama Mesin'")
            return 0
        from .baseline import load
        from .lampu import baris

        print("Mesin yang sudah punya ukuran awal:\n")
        for n in datas:
            b = load(n)
            print(f"  {n:<26} {baris(b.rms_mm_s, b.fault)}   (direkam {b.waktu[:16]})")
        return 0

    if args.cmd == "rekam":
        from .baseline import Baseline, logbook, save
        from .detect import analyze
        from .lampu import baris, status_praktis

        model = _model_rpm(args.rpm, args.fs)
        sig = simulate(args.simulasi, 1.0, args.fs, args.rpm, args.severity, seed=args.seed)
        r = analyze(sig, args.fs, model, args.rpm)
        b = Baseline(nama_mesin=args.nama, rms_mm_s=round(r.rms_velocity_mm_s, 3),
                     fault=r.fault, rpm=args.rpm, fs=args.fs, catatan=args.catatan)
        p = save(b)
        print(f"\nBaseline tersimpan untuk '{args.nama}'")
        print(f"  {baris(r.rms_velocity_mm_s, r.fault, r.confidence)}")
        print(f"  status : {status_praktis(r.rms_velocity_mm_s)}")
        print(f"  disimpan di: {p}")
        print("\nMulai sekarang ukur mesin ini tiap hari dengan:")
        print(f"  python -m vibracheck bandingkan {args.nama!r}")
        print(f"\n{_langkah_berikutnya()}")
        logbook(args.nama, f"REKAM baseline {r.rms_velocity_mm_s:.2f} mm/s ({r.fault}) {args.catatan}")
        return 0

    if args.cmd == "bandingkan":
        from .baseline import compare, load, logbook
        from .detect import analyze
        from .lampu import baris, status_praktis

        model = _model_rpm(args.rpm, args.fs)
        sig = simulate(args.simulasi, 1.0, args.fs, args.rpm, args.severity, seed=args.seed)
        r = analyze(sig, args.fs, model, args.rpm)
        b = load(args.nama)
        if b is None:
            print(f"\nBelum ada baseline untuk '{args.nama}'.")
            print(f"Rekam dulu:  python -m vibracheck rekam {args.nama!r}")
            return 1
        c = compare(r.rms_velocity_mm_s, b.rms_mm_s)
        print(f"\nMesin      : {args.nama}")
        print(f"Baseline   : {baris(b.rms_mm_s, b.fault)}   (direkam {b.waktu[:16]})")
        print(f"Sekarang   : {baris(r.rms_velocity_mm_s, r.fault, r.confidence)}")
        print(f"Perubahan  : {c['persen']}  (×{c['rasio']})" if c.get("rasio") else "Perubahan  : —")
        print(f"Kesimpulan : {str(c['verdict']).upper()} — {c['keterangan']}")

        # rekomendasi praktis berdasarkan gabungan lampu + baseline
        from .lampu import pesan

        status = status_praktis(r.rms_velocity_mm_s)
        print(f"\nStatus     : {pesan(status)}")
        if status == "MERAH" or c["verdict"] == "buruk":
            print("             → Cek fisik: baut longgar, kopling, bantalan, oli.")
        elif status == "KUNING" or c["verdict"] == "perhatikan":
            print("             → Catat tanggal ini, ukur lagi besok.")
        logbook(args.nama, f"UKUR {r.rms_velocity_mm_s:.2f} mm/s vs {b.rms_mm_s:.2f} → {c['verdict']}")
        return 0

    if args.cmd == "sensor":
        from .capture import read_block
        from .detect import analyze

        model = _model_rpm(args.rpm, args.fs)
        print(f"Membaca dari {args.port} @ {args.baud} baud ({args.fs:.0f} Hz)\n")
        readings = []
        for i in range(args.windows):
            block = read_block(args.port, args.baud, max_samples=int(args.fs * 2), fs=args.fs)
            r = analyze(block, args.fs, model, args.rpm)
            readings.append(r)
            print(f"#{i + 1:02d} {r.line()}")
        p1 = to_csv(readings, args.csv)
        Path = __import__("pathlib").Path
        Path("laporan_getaran.md").write_text(to_markdown(readings), encoding="utf-8")
        print(f"\n{verdict(readings)}\n\nCSV → {p1.resolve()}")
        return 0

    if args.cmd == "demo":
        model = _model_rpm(args.rpm, args.fs)
        print(f"Model dilatih (simulasi, RPM {args.rpm:.0f}). Sekarang 'mengukur'...\n")
        for fault in ("normal", "unbalance", "misalignment", "bearing_fault", "looseness"):
            sig = simulate(fault, 1.0, args.fs, args.rpm, 0.85, seed=args.seed)
            print(f"{fault:<14} → {_report(model, sig, args.fs, args.rpm)}")
        print("\nKalau nanti menemukan salah satu jenis ini di bengkel,")
        print("langkahnya ada di: python -m vibracheck perbaikan <jenis>")
        print("Contoh:  python -m vibracheck perbaikan bearing_fault --status KUNING")
        return 0

    if args.cmd == "analyze":
        from .detect import analyze
        from .lampu import status_praktis

        model = _model_rpm(args.rpm, args.fs)
        sig = simulate(args.fault, 1.0, args.fs, args.rpm, args.severity, seed=args.seed)
        r = analyze(sig, args.fs, model, args.rpm)
        print(f"Analisa: {args.fault} (severity {args.severity})")
        print(r.line())
        print("   → " + " | ".join(r.notes))
        status = status_praktis(r.rms_velocity_mm_s)
        print(f"\nYang harus dilakukan:\n{_checks(r.fault, status)}")
        return 0

    if args.cmd == "watch":
        model = _model_rpm(args.rpm, args.fs)
        from .detect import analyze

        print(f"Memantau (simulasi: {args.fault}) — {args.windows} jendela @ {args.fs:.0f} Hz\n")
        readings = []
        for i in range(args.windows):
            sev = 0.2 + 0.8 * i / max(1, args.windows - 1)   # kerusakan makin parah
            sig = simulate(args.fault, 1.0, args.fs, args.rpm, sev, seed=i)
            r = analyze(sig, args.fs, model, args.rpm)
            readings.append(r)
            print(f"#{i + 1:02d} {r.line()}")
        p1 = to_csv(readings, args.csv)
        Path = __import__("pathlib").Path
        Path(args.md).write_text(to_markdown(readings), encoding="utf-8")
        print(f"\n{verdict(readings)}\n")
        from .lampu import status_praktis

        worst = max(readings, key=lambda r: ('ABCD'.index(r.iso_zone), r.rms_velocity_mm_s))
        print(f"Yang harus dilakukan (berdasarkan pembacaan terburuk):\n"
              f"{_checks(worst.fault, status_praktis(worst.rms_velocity_mm_s))}\n")
        print(f"CSV   → {p1.resolve()}")
        print(f"Laporan → {Path(args.md).resolve()}")
        return 0

    if args.cmd == "perbaikan":
        from .perbaikan import CHECKLISTS, semua_dugaan, tampilkan

        if args.semua:
            print("Checklist perbaikan — semua dugaan kerusakan\n")
            for f in ("normal", *sorted(semua_dugaan())):
                print(tampilkan(f, args.status))
                print()
            return 0
        print(tampilkan(args.fault, args.status))
        return 0

    if args.cmd == "laporan":
        from .laporan import buat_laporan, isi_log_demo, simpan_laporan

        rows = isi_log_demo() if args.contoh else None
        md = buat_laporan(judul=args.judul, siswa=args.siswa,
                          sekolah=args.sekolah, pembimbing=args.pembimbing, rows=rows)
        from pathlib import Path as _P

        out = _P(args.out)
        out.write_text(md, encoding="utf-8")
        if args.contoh:
            print("(pakai data contoh — isi catatan sungguhan pakai rekam/bandingkan dulu)")
        print(f"Laporan PKL tersimpan → {out.resolve()}")
        print(f"Panjang: {len(md)} karakter, {md.count(chr(10))} baris.")
        print("Buka dengan editor apa pun, lalu 'Save as Word/Docs' kalau diminta format .docx.")
        return 0

    if args.cmd == "coba-semua":
        model = build_model(n_per_fault=40, fs=args and 2000.0 or 2000.0, rpm=1500.0)
        print("Menguji akurasi model pada data yang belum pernah dilihat:\n")
        benar = total = 0
        for fault in FAULTS:
            hits = 0
            for i in range(args.n):
                sev = 0.3 + 0.7 * (i / max(1, args.n - 1))
                sig = simulate(fault, 1.0, 2000.0, 1500.0, sev, seed=1000 + i)
                res = model.predict(sig, 2000.0, 1500.0)
                total += 1
                if res["fault"] == fault:
                    hits += 1
                    benar += 1
            print(f"  {fault:<14} benar {hits}/{args.n}  ({hits/args.n:.0%})")
        print(f"\nAkurasi keseluruhan: {benar}/{total} = {benar/total:.0%}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())