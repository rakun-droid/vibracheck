"""Tes perekam & pengelola data: CSV, satuan, potongan, dan manifest.

Tidak ada hardware di sini — berkas dibuat sementara memakai simulate().
"""

import shutil
import tempfile

import numpy as np

from vibracheck import rekaman
from vibracheck.simulate import simulate

FS, RPM = 1000.0, 1750.0


class FolderUji:
    def __enter__(self):
        self.tmp = tempfile.mkdtemp(prefix="vibracheck-rek-")
        self.asli = (rekaman.DIR, rekaman.DATA_DIR, rekaman.MANIFEST)
        rekaman.DIR = rekaman.DIR.__class__(self.tmp)
        rekaman.DATA_DIR = rekaman.DIR / "data"
        rekaman.MANIFEST = rekaman.DIR / "rekaman.json"
        self.tulis = rekaman.DIR.__class__(self.tmp)
        return self.tmp

    def __exit__(self, *a):
        rekaman.DIR, rekaman.DATA_DIR, rekaman.MANIFEST = self.asli
        shutil.rmtree(self.tmp, ignore_errors=True)
        return False


def _csv(pathnya, fault="normal", sev=0.3, detik=12.0, kolom_waktu=True, seed=5):
    """Bikin berkas CSV mirip ekspor ponsel (time,ax,ay,az)."""
    s = simulate(fault, detik, FS, RPM, sev, seed=seed)
    from pathlib import Path

    p = Path(pathnya)
    with p.open("w", encoding="utf-8") as fh:
        if kolom_waktu:
            fh.write("time,ax,ay,az\n")
            t = np.arange(len(s)) / FS
            for i in range(len(s)):
                fh.write(f"{t[i]:.5f},{s[i]*0.4:.5f},{s[i]*0.4:.5f},{s[i]*0.8:.5f}\n")
        else:
            fh.write("ax,ay,az\n")
            for v in s:
                fh.write(f"{v:.5f},{v:.5f},{v:.5f}\n")
    return p


# ------------------------------------------------- jangan baca kolom waktu!
def test_baca_csv_mengabaikan_kolom_waktu():
    with FolderUji() as tmp:
        from pathlib import Path

        p = _csv(Path(tmp) / "waktu.csv", "looseness", 0.8)
        sig_ok, fs = rekaman.baca_csv(p, sumbu="magnitudo")
        # kalau kolom waktu ikut dihitung, magnitudo akan raksasa (karena t²)
        assert np.max(np.abs(sig_ok)) < 100, (
            "magnitudo kemungkinan ikut memasukkan kolom waktu — hasil jadi sampah"
        )


def test_baca_csv_menebak_fs_dari_kolom_waktu():
    with FolderUji() as tmp:
        from pathlib import Path

        p = _csv(Path(tmp) / "fs.csv", kolom_waktu=True)
        _, fs = rekaman.baca_csv(p, sumbu="magnitudo")
        assert abs(fs - FS) < 1.0, f"fs seharusnya {FS}, dapat {fs}"


def test_baca_csv_tanpa_kolom_waktu_jalan():
    with FolderUji() as tmp:
        from pathlib import Path

        p = _csv(Path(tmp) / "nolwaktu.csv", kolom_waktu=False)
        sig, _ = rekaman.baca_csv(p, sumbu="magnitudo")
        assert len(sig) > 100
        # tanpa kolom waktu & tanpa --fs → 1000 Hz (tebakan yang harus dikoreksi)
        _, fs = rekaman.baca_csv(p, sumbu="magnitudo")
        assert fs == 1000.0


def test_baca_csv_sumbu_tunggal():
    with FolderUji() as tmp:
        from pathlib import Path

        p = _csv(Path(tmp) / "sumbu.csv")
        sig, _ = rekaman.baca_csv(p, sumbu=2)   # sumbu ke-3 setelah waktu dilewati
        assert len(sig) > 100


def test_baca_csv_error_jelas_bukan_crash():
    from pathlib import Path

    try:
        rekaman.baca_csv("/tidak/ada.csv")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("berkas hilang harus FileNotFoundError")
    with FolderUji() as tmp:
        p = Path(tmp) / "satu.csv"
        p.write_text("nilai\n1\n2\n3\n", encoding="utf-8")
        try:
            rekaman.baca_csv(p, sumbu="magnitudo")
        except ValueError:
            pass
        else:
            raise AssertionError("1 kolom tidak bisa magnitudo, harus ValueError")


# --------------------------------------------------------------- satuan
def test_konversi_satuan():
    x = np.array([1.0])
    assert abs(rekaman.konversi(x, "g")[0] - 9.80665) < 1e-6
    assert rekaman.konversi(x, "ms2")[0] == 1.0
    assert rekaman.konversi(x, "biar")[0] == 1.0
    # g ≈ 9,8× m/s² — kalau tertukar, model belajar perbandingan yang salah
    assert abs(rekaman.konversi(x, "g")[0] / rekaman.konversi(x, "ms2")[0] - 9.80665) < 1e-6


# -------------------------------------------------------------- potongan
def test_potong_menghasilkan_banyak_jendela():
    x = np.arange(20000)
    parts = rekaman.potong(x, FS, detik=2.0, tumpang=0.5)
    # 20s dengan jendela 2s dan tumpang tindih 50% → 19 potongan
    assert len(parts) == 19, f"19 jendela dari 20s, dapat {len(parts)}"
    assert all(len(p) == FS * 2 for p in parts)


def test_potong_tanpa_tumpang_lebih_sedikit():
    x = np.arange(20000)
    parts = rekaman.potong(x, FS, detik=2.0, tumpang=0.0)
    assert len(parts) == 10, f"10 jendela dari 20s tanpa tumpang, dapat {len(parts)}"


def test_potong_sinyal_pendek_tidak_bikin_jendela_palsu():
    # sinyal lebih pendek dari satu jendela → tidak ada potongan (bukan jendela palsu)
    assert rekaman.potong(np.zeros(100), FS, detik=2.0) == []


# -------------------------------------------------------------- manifest
def test_tambah_hapus_dan_statistik():
    with FolderUji() as tmp:
        from pathlib import Path

        p = _csv(Path(tmp) / "a.csv", "normal", 0.05)
        e, peringatan = rekaman.tambah(p, "normal", mesin="Mesin A", rpm=RPM,
                                       satuan="g", catatan="uji")
        assert e.n_jendela > 0
        assert e.id.startswith("normal-")
        # berkas asli disalin (tidak dipindah)
        assert p.exists()
        assert rekaman.statistik()["normal"] == e.n_jendela
        assert rekaman.hapus(e.id) is True
        assert rekaman.hapus(e.id) is False
        assert rekaman.statistik() == {}


def test_id_unik_walau_ditambahkan_bersamaan():
    with FolderUji() as tmp:
        from pathlib import Path

        ids = set()
        for i in range(5):
            p = _csv(Path(tmp) / f"b{i}.csv", "looseness", 0.5)
            e, _ = rekaman.tambah(p, "looseness")
            ids.add(e.id)
        assert len(ids) == 5, "id harus unik walau ditambahkan di detik yang sama"


def test_label_tidak_dikenal_ditolak():
    with FolderUji() as tmp:
        from pathlib import Path

        p = _csv(Path(tmp) / "c.csv")
        try:
            rekaman.tambah(p, "mesin-meledak")
        except ValueError as exc:
            assert "tidak dikenal" in str(exc)
        else:
            raise AssertionError("label sembarangan harus ditolak")


def test_siap_latih_butuh_2_label():
    assert rekaman.siap_latih({"normal": 10, "looseness": 2}) is False
    assert rekaman.siap_latih({"normal": 10, "looseness": 10}) is True
    assert rekaman.siap_latih({"normal": 10}) is False


def test_laporan_kelebihan_jujur():
    kb = rekaman.kelebihan({"normal": 10, "looseness": 3}, min_sampel=5)
    assert kb["siap"] == ["normal"]
    assert kb["kurang_banyak"] == ["looseness"]
    assert "unbalance" in kb["belum_ada"]


def test_dataset_urut_dan_lengkap():
    with FolderUji() as tmp:
        from pathlib import Path

        for i, (f, lab, sev) in enumerate((("n.csv", "normal", 0.05),
                                            ("u.csv", "unbalance", 0.7))):
            _csv(Path(tmp) / f, lab, sev)
            rekaman.tambah(Path(tmp) / f, lab, rpm=RPM)
        S, L, ID = rekaman.dataset()
        assert len(S) == len(L) == len(ID)
        assert set(L) == {"normal", "unbalance"}
        assert len(set(ID)) == 2, "harus ada 2 id rekaman berbeda"