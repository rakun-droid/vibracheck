"""Tes baseline: rekam, bandingkan, dan hitung rasio.

Dijalankan tanpa pytest (mengikuti gaya project ini). Semua tes pakai
folder sementara, jadi data asli di ~/.local/share/vibracheck aman.
"""

import shutil
import tempfile

from vibracheck import baseline as bl
from vibracheck.baseline import Baseline, compare, list_all, load, logbook, save


class FolderUji:
    """Pengganti fixture pytest: membuat folder sementara & mengarahkan baseline ke sana."""

    def __enter__(self):
        self.tmp = tempfile.mkdtemp(prefix="vibracheck-test-")
        self.asli_dir, self.asli_file = bl.DIR, bl.FILE
        bl.DIR = bl.DIR.__class__(self.tmp)
        bl.FILE = bl.DIR / "baseline.json"
        return self.tmp

    def __exit__(self, *a):
        bl.DIR, bl.FILE = self.asli_dir, self.asli_file
        shutil.rmtree(self.tmp, ignore_errors=True)
        return False


def test_simpan_dan_muat():
    with FolderUji():
        save(Baseline(nama_mesin="Mesin Bubut 1", rms_mm_s=1.1, fault="normal"))
        b = load("Mesin Bubut 1")
        assert b is not None and abs(b.rms_mm_s - 1.1) < 1e-9
        assert "mesin bubut 1" in list_all()


def test_nama_tidak_perlu_huruf_besar_kecil():
    with FolderUji():
        save(Baseline(nama_mesin="Kompresor A", rms_mm_s=2.0))
        assert load("kompresor a") is not None
        assert load("KOMPRESOR A") is not None
        # tidak ada duplikat entri
        assert list_all() == ["kompresor a"]


def test_muat_yang_belum_ada():
    with FolderUji():
        assert load("Mesin Hantu") is None
        assert list_all() == []


def test_compare_naik_tajam():
    c = compare(4.0, 1.0)
    assert c["verdict"] == "buruk"
    assert c["rasio"] == 4.0
    assert c["persen"] == "+300%"


def test_compare_naik_sedikit():
    assert compare(1.3, 1.0)["verdict"] == "perhatikan"
    # di bawah 30% belum perlu dikhawatirkan
    assert compare(1.29, 1.0)["verdict"] == "stabil"


def test_compare_membaik_dan_stabil():
    assert compare(0.7, 1.0)["verdict"] == "membaik"
    assert compare(1.1, 1.0)["verdict"] == "stabil"


def test_compare_tanpa_baseline_jujur():
    c = compare(2.5, 0.0)
    assert c["verdict"] == "tidak-ada-baseline"
    assert c["rasio"] is None
    assert "rekam" in c["keterangan"]


def test_persen_selalu_bertanda():
    assert compare(2.0, 1.0)["persen"] == "+100%"
    assert compare(0.5, 1.0)["persen"] == "-50%"


def test_logbook_menambah_bukan_menimpa():
    with FolderUji():
        p = logbook("Mesin Bubut 1", "UKUR 1.10 mm/s vs 0.90 → stabil")
        logbook("Mesin Bubut 1", "UKUR 1.20 mm/s vs 0.90 → stabil")
        teks = p.read_text(encoding="utf-8")
        assert len(teks.splitlines()) == 2
        assert "UKUR 1.10 mm/s" in teks
        assert "Mesin Bubut 1" in teks


def test_baseline_waktu_otomatis_isi():
    with FolderUji():
        b = Baseline(nama_mesin="X", rms_mm_s=1.0)
        assert b.waktu  # diisi sendiri oleh __post_init__
        save(b)
        assert load("X").waktu == b.waktu