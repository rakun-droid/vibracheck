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
    return p


def _model_rpm(rpm: float, fs: float):
    return build_model(n_per_fault=60, fs=fs, rpm=rpm)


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
        return 0

    if args.cmd == "analyze":
        model = _model_rpm(args.rpm, args.fs)
        sig = simulate(args.fault, 1.0, args.fs, args.rpm, args.severity, seed=args.seed)
        print(f"Analisa: {args.fault} (severity {args.severity})\n{_report(model, sig, args.fs, args.rpm)}")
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
        print(f"CSV   → {p1.resolve()}")
        print(f"Laporan → {Path(args.md).resolve()}")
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