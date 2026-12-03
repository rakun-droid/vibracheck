"""Tes generator laporan PKL.

Yang dibutuhkan dari modul ini: angka muncul di tabel, status cocok dengan
ambang, dan mesin bermasalah menyertakan langkah perbaikan.
"""

from vibracheck.laporan import baca_log, buat_laporan, isi_log_demo, simpan_laporan


def _md():
    return buat_laporan(
        siswa="Raihan",
        sekolah="SMK Teknik Mesin",
        pembimbing="Bpk Andi",
        rows=isi_log_demo(),
    )


def test_laporan_memuat_identitas():
    md = _md()
    assert "# Laporan Praktik Kerja Lapangan" in md
    assert "Raihan" in md and "Bpk Andi" in md
    assert "SMK Teknik Mesin" in md


def test_ada_tabel_dengan_angka_rms():
    md = _md()
    assert "| Tanggal | Mesin | RMS (mm/s) |" in md
    assert "0.71" in md          # angka dari catatan contoh
    assert "2.93" in md


def test_status_cocok_dengan_ambang():
    md = _md()
    # 2.93 > 2.8 → harus MERAH, bukan HIJAU
    baris = [l for l in md.splitlines() if "2.93" in l][0]
    assert "MERAH" in baris
    # 0.71 → hijau
    baris_hijau = [l for l in md.splitlines() if "0.71" in l][0]
    assert "HIJAU" in baris_hijau


def test_periode_terisi_dari_catatan():
    md = _md()
    assert "2026-11-03 s.d. 2026-11-17" in md


def test_mesin_bermasalah_masuk_bagian_tindakan():
    md = _md()
    assert "Tindakan yang Dilakukan" in md
    bagian = md.split("## 4.")[1].split("## 5.")[0]
    assert "Mesin Bubut 1" in bagian
    assert "baut" in bagian.lower()


def test_tanpa_data_tidak_bikin_laporan_kosong():
    md = buat_laporan(siswa="A", rows=[])
    assert "belum ada data" in md.lower()
    assert "## 5. Kesimpulan" in md


def test_simpan_laporan_nulis_berkas(tmp_path=None):
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "lp.md"
        p = simpan_laporan(out, siswa="S", rows=isi_log_demo())
        assert p.exists()
        assert len(p.read_text(encoding="utf-8")) > 1000


def test_baca_log_log_format_yang_kita_tulis():
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "catatan.log"
        f.write_text(
            "2026-11-03 08:10 | Mesin Bubut 1 | REKAM baseline 0.67 mm/s (normal)\n"
            "baris sampah tanpa format\n"
            "2026-11-04 08:05 | Mesin Bubut 1 | UKUR 0.71 mm/s vs 0.67 → stabil\n",
            encoding="utf-8",
        )
        baris = baca_log(f)
        assert len(baris) == 2
        assert baris[0].rms == 0.67 and baris[0].jenis == "REKAM"
        assert baris[1].rms == 0.71 and baris[1].jenis == "UKUR"


def test_laporan_dengan_hanya_baris_rekam_tidak_crash():
    from vibracheck.laporan import Catatan

    md = buat_laporan(siswa="S", rows=[Catatan("2026-11-03 08:10", "M", "REKAM baseline 0.5 mm/s (normal)")])
    assert "REKAM" in md