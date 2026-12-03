"""CLI VibraCheck — `python -m vibracheck <perintah>`."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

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

    dt = sub.add_parser("data", help="kelola rekaman getaran sendiri (CSV) untuk melatih model")
    dts = dt.add_subparsers(dest="data_cmd", required=True)

    dt_add = dts.add_parser("tambah", help="daftarkan sebuah berkas CSV sebagai data latih")
    dt_add.add_argument("berkas", help="berkas CSV hasil ekspor/ponsel/ESP32")
    dt_add.add_argument("--label", required=True,
                        help="kondisi mesin saat direkam: normal / unbalance / "
                             "misalignment / bearing_fault / looseness")
    dt_add.add_argument("--mesin", default="?", help="nama mesin (buat catatan)")
    dt_add.add_argument("--fs", type=float, default=None,
                        help="sample rate asli berkas (Hz). Kalau kosong, dipakai 1000 Hz")
    dt_add.add_argument("--rpm", type=float, default=0.0,
                        help="putaran mesin saat direkam (rev/menit) — penting buat fitur")
    dt_add.add_argument("--sumbu", default="magnitudo",
                        help="kolom mana yang dipakai: angka (0=pertama) atau 'magnitudo' "
                             "(gabungan 3 sumbu, default)")
    dt_add.add_argument("--satuan", default="g", choices=["g", "ms2", "biar"],
                        help="satuan percepatan di berkas (default g)")
    dt_add.add_argument("--jendela", type=float, default=2.0, help="panjang tiap potongan (detik)")
    dt_add.add_argument("--catatan", default="")

    dt_ls = dts.add_parser("list", help="lihat semua rekaman + apa yang masih kurang")
    dt_ls.add_argument("--semua", action="store_true", help="tampilkan semua entri satu per satu")

    dt_rm = dts.add_parser("hapus", help="buang satu rekaman (pakai id dari 'data list')")
    dt_rm.add_argument("id", help="id rekaman, mis. normal-20261204-091500")

    dt_rec = dts.add_parser("rekam", help="REKAM langsung dari ESP32/serial jadi berkas data")
    dt_rec.add_argument("--label", required=True, help="kondisi mesin saat direkam")
    dt_rec.add_argument("--port", default="/dev/ttyUSB0")
    dt_rec.add_argument("--baud", type=int, default=115200)
    dt_rec.add_argument("--fs", type=float, default=1000.0)
    dt_rec.add_argument("--rpm", type=float, default=0.0)
    dt_rec.add_argument("--detik", type=float, default=20.0, help="durasi per rekaman")
    dt_rec.add_argument("--mesin", default="?")
    dt_rec.add_argument("--ulang", type=int, default=1, help="rekam beberapa kali berturut")

    lp = sub.add_parser("laporan", help="buat laporan PKL (markdown) dari catatan harian")
    lp.add_argument("--siswa", default="(nama siswa)")
    lp.add_argument("--sekolah", default="(nama sekolah)")
    lp.add_argument("--pembimbing", default="(nama pembimbing)")
    lp.add_argument("--judul", default="Laporan Praktik Kerja Lapangan")

    cc = sub.add_parser("cek-csv", help="analisa sebuah berkas rekaman (CSV) pakai model aktif")
    cc.add_argument("berkas", help="berkas CSV hasil ekspor/ponsel/al-ukur")
    cc.add_argument("--fs", type=float, default=None,
                    help="sample rate (Hz). Kosongkan kalau ada kolom waktu di berkas")
    cc.add_argument("--rpm", type=float, default=0.0, help="putaran mesin saat direkam")
    cc.add_argument("--sumbu", default="magnitudo", help="angka indeks sumbu atau 'magnitudo'")
    cc.add_argument("--satuan", default="g", choices=["g", "ms2", "biar"],
                    help="satuan percepatan di berkas (default g)")

    lt = sub.add_parser("latih", help="latih model dari rekaman sendiri (bukan simulasi)")
    lt.add_argument("--min-sampel", type=int, default=5,
                    help="minimal potongan per label (default 5)")

    md = sub.add_parser("model", help="model aktif sekarang + cara ganti")
    md.add_argument("--pakai-simulasi", action="store_true",
                    help="buang model sendiri, kembali pakai model bawaan simulasi")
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


def _model_aktif(rpm: float, fs: float):
    """Model dari rekaman sendiri kalau sudah dilatih, kalau tidak model simulasi."""
    from .latih import muat_atau_simulasi

    return muat_atau_simulasi(fs=fs, rpm=rpm)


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

        model, sumber = _model_aktif(args.rpm, args.fs)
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

        model, sumber = _model_aktif(args.rpm, args.fs)
        sig = simulate(args.simulasi, 1.0, args.fs, args.rpm, args.severity, seed=args.seed)
        r = analyze(sig, args.fs, model, args.rpm)
        b = load(args.nama)
        if b is not None and sumber == "rekaman-sendiri":
            print("\n  ⚠ ukuran 'sekarang' ini dari SIMULASI sementara model dilatih dari "
                  "rekaman sendiri — skala beda. Angka RMS tetap berguna sebagai "
                  "perbandingan, tapi jenis kerusakannya belum tentu tepat.")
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

        model, sumber = _model_aktif(args.rpm, args.fs)
        sig = simulate(args.fault, 1.0, args.fs, args.rpm, args.severity, seed=args.seed)
        r = analyze(sig, args.fs, model, args.rpm)
        print(f"Analisa: {args.fault} (severity {args.severity}) [model {sumber}]")
        if sumber == "rekaman-sendiri":
            print("  ⚠ Data di bawah SIMULASI, modelmu dilatih dari rekaman sendiri — "
                  "skalanya beda, hasilnya belum tentu benar. Coba modelmu dengan "
                  "berkas sungguhan:\n    python -m vibracheck cek-csv rekaman.csv --rpm 1750")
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
        Path(args.md).write_text(to_markdown(readings), encoding="utf-8")
        print(f"\n{verdict(readings)}\n")
        from .lampu import status_praktis

        worst = max(readings, key=lambda r: ('ABCD'.index(r.iso_zone), r.rms_velocity_mm_s))
        print(f"Yang harus dilakukan (berdasarkan pembacaan terburuk):\n"
              f"{_checks(worst.fault, status_praktis(worst.rms_velocity_mm_s))}\n")
        print(f"CSV   → {p1.resolve()}")
        print(f"Laporan → {Path(args.md).resolve()}")
        return 0

    if args.cmd == "data":
        from . import rekaman
        from .rekaman import LABEL_DAFTAR, kelebihan, hapus as _hapus_rek

        # ---- data tambah ----
        if args.data_cmd == "tambah":
            try:
                sumbu = args.sumbu
                if sumbu.lower() != "magnitudo":
                    sumbu = int(sumbu)
            except ValueError:
                print(f"--sumbu harus angka atau 'magnitudo', bukan '{args.sumbu}'")
                return 2
            try:
                entri, peringatan = rekaman.tambah(
                    args.berkas, args.label, mesin=args.mesin, fs=args.fs,
                    rpm=args.rpm, sumbu=sumbu, jendela_s=args.jendela,
                    satuan=args.satuan, catatan=args.catatan,
                )
            except (ValueError, FileNotFoundError) as exc:
                print(f"Gagal menambah: {exc}")
                return 2
            print(f"Tersimpan: {entri.label} — {entri.n_jendela} potongan latih "
                  f"(jendela {entri.jendela_s}s @ {entri.fs:.0f} Hz, satuan {entri.satuan})")
            print(f"  id      : {entri.id}")
            print(f"  mesin   : {entri.mesin}   RPM: {entri.rpm or '-'}   sumbu: {entri.sumbu}")
            print(f"  berkas  : {entri.berkas}")
            for w in peringatan:
                print(f"  ⚠ {w}")
            print(f"\nLangkah berikutnya: python -m vibracheck data list")
            return 0

        # ---- data list ----
        if args.data_cmd == "list":
            rows = rekaman.baca_manifest()
            stat = rekaman.statistik(rows)
            if not rows:
                print("Belum ada rekaman sendiri. Alat masih pakai model SIMULASI.\n")
                print("Mulai dengan 2 langkah:\n")
                print("  1. Ekspor data getaran jadi CSV (ponsel / alat ukur / ESP32),")
                print("     atau rekam langsung: python -m vibracheck data rekam --label normal")
                print("  2. python -m vibracheck data tambah berkas.csv --label normal "
                      "--mesin 'Nama Mesin' --rpm 1750")
                print("\nUlangi untuk kondisi lain: " + ", ".join(LABEL_DAFTAR))
                return 0
            print(f"Rekaman sendiri: {len(rows)} berkas, {sum(stat.values())} potongan latih\n")
            for l in sorted(stat):
                tanda = "✓" if stat[l] >= 5 else "!"
                print(f"  {tanda} {l:<14} {stat[l]:>4} potongan")
            kb = kelebihan(stat, min_sampel=5)
            print()
            if kb["siap"]:
                print(f"  siap dilatih : {', '.join(kb['siap'])}")
            if kb["kurang_banyak"]:
                print(f"  masih kurang : {', '.join(kb['kurang_banyak'])} (butuh 5+)")
            if kb["belum_ada"]:
                print(f"  belum direkam: {', '.join(kb['belum_ada'])}")
            if len(kb["siap"]) >= 2:
                print("\nBisa dilatih sekarang: python -m vibracheck latih")
            if args.semua:
                print("\nDaftar berkas:")
                for r in sorted(rows, key=lambda x: x.waktu):
                    print(f"  {r.id:<28} {r.label:<14} {r.mesin:<20} "
                          f"{r.fs:.0f}Hz rpm={r.rpm or '-':<5} {Path(r.berkas).name}")
            return 0

        # ---- data hapus ----
        if args.data_cmd == "hapus":
            if _hapus_rek(args.id):
                print(f"'{args.id}' dihapus. Sisa: {sum(rekaman.statistik().values())} potongan.")
                print("Latih ulang supaya model ikut menyesuaian: python -m vibracheck latih")
                return 0
            print(f"id '{args.id}' tidak ditemukan. Lihat daftar: python -m vibracheck data list --semua")
            return 1

        # ---- data rekam (butuh hardware) ----
        if args.data_cmd == "rekam":
            from .capture import read_block, serial_available
            from .rekaman import _waktu_stempel

            if not serial_available():
                print("pyserial belum terpasang. Jalankan: pip install pyserial")
                print("Atau pakai CSV: python -m vibracheck data tambah <berkas.csv> --label ...")
                return 2
            n_sampel = int(args.fs * args.detik)
            berhasil = 0
            for i in range(1, args.ulang + 1):
                print(f"\n[{i}/{args.ulang}] Merekam {args.detik:.0f}s dari {args.port} "
                      f"({args.fs:.0f} Hz) — label: {args.label}")
                try:
                    block = read_block(args.port, args.baud, max_samples=n_sampel, fs=args.fs)
                except Exception as exc:  # noqa: BLE001
                    print(f"  gagal: {exc}")
                    continue
                if len(block) < args.fs * args.detik * 0.5:
                    print(f"  data terlalu sedikit ({len(block)} sampel) — dilewati")
                    continue
                tujuan = Path("/tmp") / f"vibracheck-rekam-{_waktu_stempel()}.csv"
                tujuan.write_text(
                    "ax,ay,az\n" + "\n".join(f"{v:.5f},{v:.5f},{v:.5f}" for v in block),
                    encoding="utf-8",
                )
                entri, peringatan = rekaman.tambah(
                    tujuan, args.label, mesin=args.mesin, fs=args.fs, rpm=args.rpm,
                    sumbu="magnitudo", jendela_s=2.0, satuan="g",
                    catatan=f"direkam serial {args.port}",
                )
                print(f"  ✓ {entri.n_jendela} potongan → id {entri.id}")
                for w in peringatan:
                    print(f"    ⚠ {w}")
                berhasil += 1
            print(f"\nSelesai: {berhasil} rekaman. Lanjut: python -m vibracheck data list")
            return 0

    if args.cmd == "latih":
        from .latih import BelumCukupData, latih as _latih

        try:
            lap = _latih(min_sampel=args.min_sampel, verbose=True)
        except BelumCukupData as exc:
            print(exc)
            return 1
        print(f"\nModel dilatih dari data SENDIRI: {lap['n_potongan']} potongan, "
              f"{lap['n_rekaman']} rekaman")
        print("  label & jumlah potongan:")
        for l, n in lap["label"].items():
            print(f"    {l:<14} {n:>4}")
        if lap.get("model_tersimpan"):
            print(f"  model tersimpan → {lap['model_tersimpan']}")
        print("\nMulai sekarang `analyze` & `bandingkan` otomatis memakai model INI.")
        print("Kalau mau balik ke model simulasi: python -m vibracheck model --pakai-simulasi")
        if lap["akurasi"] is not None and lap["akurasi"] < 0.7:
            print("\nCatatan: akurasi di bawah 70%. Banyak kemungkinan labelnya kurang "
                  "jelas atau rekamannya terlalu berbeda (mesin/RPM lain).")
        return 0

    if args.cmd == "model":
        from .latih import hapus_model, info as _info_model

        info = _info_model()
        if args.pakai_simulasi:
            if hapus_model():
                print("Model sendiri dihapus. Kembali ke model SIMULASI.")
            else:
                print("Tidak ada model sendiri — memang sudah pakai simulasi.")
            return 0
        if not info["ada"]:
            print("Model aktif : SIMULASI (bawaan, belum ada rekaman sendiri)")
            print("\nBuat model sendiri:")
            print("  python -m vibracheck data tambah berkas.csv --label normal --rpm 1750")
            print("  python -m vibracheck data list")
            print("  python -m vibracheck latih")
            return 0
        meta = info["meta"] or {}
        print("Model aktif : REKAMAN SENDIRI")
        print(f"  dibuat    : {meta.get('dibuat', '-')}")
        print(f"  sumber    : {meta.get('sumber', '-')}")
        print(f"  sampel    : {meta.get('n_sampel', '-')} potongan "
              f"({meta.get('n_rekaman', '-')} rekaman)")
        print(f"  akurasi   : {meta.get('akurasi') if meta.get('akurasi') is not None else 'belum bisa diuji'}")
        print(f"  kelas     : {', '.join(info['kelas'])}")
        print(f"  berkas    : {info['berkas']}")
        return 0

    if args.cmd == "cek-csv":
        from .detect import analyze
        from .lampu import baris, status_praktis
        from .rekaman import baca_csv, konversi, potong

        model, sumber = _model_aktif(args.rpm or 1500.0, args.fs or 1000.0)
        try:
            sig, fs = baca_csv(args.berkas, sumbu=args.sumbu, fs=args.fs)
        except (ValueError, FileNotFoundError) as exc:
            print(f"Gagal membaca berkas: {exc}")
            return 2
        sig = konversi(sig, args.satuan)
        windows = potong(sig, fs, detik=2.0)
        if not windows:
            print(f"Berkas terlalu pendek untuk dianalisa ({len(sig)} sampel @ {fs:.0f} Hz).")
            return 2
        print(f"Analisa: {Path(args.berkas).name}  [model {sumber}]")
        print(f"  {len(sig)} sampel @ {fs:.0f} Hz  →  {len(windows)} potongan diukur\n")
        hasil = [analyze(w, fs, model, args.rpm or None) for w in windows]
        rms_all = [r.rms_velocity_mm_s for r in hasil]
        print(f"  RMS getaran : {min(rms_all):.2f} – {max(rms_all):.2f} mm/s (tertinggi dipakai)")
        worst = max(hasil, key=lambda r: r.rms_velocity_mm_s)
        print(f"  {baris(worst.rms_velocity_mm_s, worst.fault, worst.confidence)}")
        print("  → " + " | ".join(dict.fromkeys(worst.notes)))
        hitung: dict[str, int] = {}
        for r in hasil:
            hitung[r.fault] = hitung.get(r.fault, 0) + 1
        print("\n  Sebaran hasil per potongan:")
        for f, n in sorted(hitung.items(), key=lambda kv: -kv[1]):
            print(f"    {f:<16} {n:>3} ({n/len(hasil):.0%})")
        print(f"\nYang harus dilakukan:\n{_checks(worst.fault, status_praktis(worst.rms_velocity_mm_s))}")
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