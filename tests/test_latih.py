"""Tes latih dari rekaman sendiri: evaluasi terpisah, tolak data kurang."""

import shutil
import tempfile

import numpy as np

from vibracheck import latih, rekaman
from vibracheck.detect import analyze
from vibracheck.latih import BelumCukupData
from vibracheck.simulate import simulate

FS, RPM = 1000.0, 1750.0


class FolderUji:
    def __enter__(self):
        self.tmp = tempfile.mkdtemp(prefix="vibracheck-latih-")
        self.asli = (rekaman.DIR, rekaman.DATA_DIR, rekaman.MANIFEST,
                     latih.DIR, latih.MODEL_FILE)
        rekaman.DIR = rekaman.DIR.__class__(self.tmp)
        rekaman.DATA_DIR = rekaman.DIR / "data"
        rekaman.MANIFEST = rekaman.DIR / "rekaman.json"
        latih.DIR = rekaman.DIR
        latih.MODEL_FILE = rekaman.DIR / "model.json"
        return self.tmp

    def __exit__(self, *a):
        rekaman.DIR, rekaman.DATA_DIR, rekaman.MANIFEST, latih.DIR, latih.MODEL_FILE = self.asli
        shutil.rmtree(self.tmp, ignore_errors=True)
        return False


def _rekam(tmp, label, sev, seed, berkas):
    from pathlib import Path

    s = simulate(label, 12.0, FS, RPM, sev, seed=seed)
    p = Path(tmp) / berkas
    with p.open("w", encoding="utf-8") as fh:
        fh.write("time,ax,ay,az\n")
        t = np.arange(len(s)) / FS
        for i in range(len(s)):
            fh.write(f"{t[i]:.5f},{s[i]*0.4:.5f},{s[i]*0.4:.5f},{s[i]*0.8:.5f}\n")
    return rekaman.tambah(p, label, mesin="Mesin Uji", rpm=RPM, satuan="g")


def test_tolak_kalau_data_kurang():
    with FolderUji() as tmp:
        _rekam(tmp, "normal", 0.05, 1, "n.csv")
        try:
            latih.latih(min_sampel=5, verbose=False)
        except BelumCukupData as exc:
            assert "belum cukup" in str(exc)
            assert "normal" in str(exc)      # sebutkan yang sudah ada
        else:
            raise AssertionError("1 label harus ditolak, bukan dibuat model ngawur")


def test_latih_dan_menyimpan_model():
    with FolderUji() as tmp:
        for lab, sev, i in (("normal", 0.05, 1), ("normal", 0.05, 2),
                            ("looseness", 0.7, 3), ("looseness", 0.7, 4)):
            _rekam(tmp, lab, sev, i, f"{lab}-{i}.csv")
        lap = latih.latih(min_sampel=5, verbose=False)
        assert lap["n_rekaman"] == 4, "4 rekaman harus terhitung 4"
        assert lap["n_potongan"] > 0
        assert latih.MODEL_FILE.exists()
        # setiap label punya 2 rekaman → bisa diuji terpisah (jujur)
        assert lap["uji_terpisah"] is True
        assert lap["total_uji"] > 0
        assert 0.0 <= (lap["akurasi"] or 0) <= 1.0
        assert lap["label"]["normal"] > 0 and lap["label"]["looseness"] > 0


def test_model_tersimpan_bisa_dipakai_kembali():
    with FolderUji() as tmp:
        for lab, sev, i in (("normal", 0.05, 1), ("looseness", 0.7, 3)):
            _rekam(tmp, lab, sev, i, f"{lab}-{i}.csv")
        latih.latih(min_sampel=5, verbose=False)
        info = latih.info()
        assert info["ada"] is True
        assert "normal" in info["kelas"] and "looseness" in info["kelas"]
        assert info["meta"]["sumber"] == "rekaman-sendiri"


def test_tanpa_model_pakai_simulasi():
    with FolderUji():
        m, sumber = latih.muat_atau_simulasi(FS, RPM)
        assert sumber == "simulasi"


def test_ada_model_pakai_rekaman_sendiri():
    with FolderUji() as tmp:
        for lab, sev, i in (("normal", 0.05, 1), ("looseness", 0.7, 3)):
            _rekam(tmp, lab, sev, i, f"{lab}-{i}.csv")
        latih.latih(min_sampel=5, verbose=False)
        m, sumber = latih.muat_atau_simulasi(FS, RPM)
        assert sumber == "rekaman-sendiri"
        assert sorted(m.classes_) == ["looseness", "normal"]


def test_kerusakan_yang_belum_pernah_direkam_dilaporkan_jujur():
    """Inti keamanan: model tidak boleh mengarang nama kerusakan yang belum
    pernah dilihat. Harus bilang 'tidak-dikenal'."""
    with FolderUji() as tmp:
        for lab, sev, i in (("normal", 0.05, 1), ("normal", 0.05, 2),
                            ("looseness", 0.7, 3), ("looseness", 0.7, 4)):
            _rekam(tmp, lab, sev, i, f"{lab}-{i}.csv")
        latih.latih(min_sampel=5, verbose=False)
        from vibracheck.latih import muat_atau_simulasi

        m, _ = muat_atau_simulasi(FS, RPM)
        # bearing_fault TIDAK pernah direkam/dilatih
        r = analyze(simulate("bearing_fault", 1.0, FS, RPM, 0.9, seed=9), FS, m, RPM)
        assert r.fault == "tidak-dikenal", (
            f"model menyebut '{r.fault}' untuk kerusakan yang belum dilatih — "
            "ini mengarang dan berbahaya"
        )
        assert "jaraknya" in " ".join(r.notes)


def test_hapus_model_kembali_ke_simulasi():
    with FolderUji() as tmp:
        for lab, sev, i in (("normal", 0.05, 1), ("looseness", 0.7, 3)):
            _rekam(tmp, lab, sev, i, f"{lab}-{i}.csv")
        latih.latih(min_sampel=5, verbose=False)
        assert latih.hapus_model() is True
        assert latih.hapus_model() is False
        _, sumber = latih.muat_atau_simulasi(FS, RPM)
        assert sumber == "simulasi"


def test_info_tanpa_model_jujur():
    with FolderUji():
        info = latih.info()
        assert info["ada"] is False
        assert "simulasi" in info["keterangan"]


def test_akurasi_dihitung_per_rekaman_bukan_per_potongan():
    """Kalau pemisahan latih/uji salah (per potongan), akurasi akan 100% palsu."""
    with FolderUji() as tmp:
        for lab, sev, i in (("normal", 0.05, 1), ("normal", 0.05, 2),
                            ("unbalance", 0.7, 3), ("unbalance", 0.7, 4)):
            _rekam(tmp, lab, sev, i, f"{lab}-{i}.csv")
        lap = latih.latih(min_sampel=5, verbose=False)
        # 2 rekaman uji (satu per label), bukan 1 potongan dari 1 rekaman
        assert lap["n_rekaman"] == 4
        assert lap["total_uji"] > 0 and lap["uji_terpisah"] is True