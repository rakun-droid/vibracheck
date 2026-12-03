"""Tes checklist perbaikan — yg dicari orang bukan label, tapi langkah."""

from vibracheck.perbaikan import (
    CHECKLISTS,
    STATUS_LAIN,
    checklist,
    ringkas,
    semua_dugaan,
    tampilkan,
)


def test_semua_jenis_punya_checklist():
    for f in semua_dugaan():
        langkah = checklist(f)
        assert len(langkah) >= 3, f"{f} terlalu sedikit langkah"


def test_checklist_tidak_kosong_dan_ada_tindakan_fisik():
    for f in semua_dugaan():
        teks = " ".join(checklist(f)).lower()
        # wajib menyebut benda nyata di bengkel
        assert any(k in teks for k in ("baut", "oli", "pelumas", "pelumas", "copling", "kopling", "bantalan", "poros", "kaki mesin"))


def test_checklist_selalu_berakhir_dengan_escalasi():
    for f in semua_dugaan():
        terakhir = checklist(f)[-1].lower()
        assert ("lapor" in terakhir) or ("pembimbing" in terakhir) or ("ganti" in terakhir)


def test_checklist_merah_menyuruh_berhenti():
    from vibracheck.lampu import MERAH

    teks = checklist("looseness", MERAH)
    assert any("hentikan" in t.lower() for t in teks)


def test_checklist_kuning_tidak_menyuruh_bongkar():
    from vibracheck.lampu import KUNING

    teks = " ".join(checklist("bearing_fault", KUNING)).lower()
    assert "jangan bongkar" in teks


def test_tampilkan_ada_judul_dan_penomoran():
    out = tampilkan("unbalance", "MERAH")
    assert "Dugaan" in out
    assert "1." in out and "5." in out


def test_semua_status_punya_pesan():
    from vibracheck.lampu import HIJAU, KUNING, MERAH

    for s in (HIJAU, KUNING, MERAH):
        assert STATUS_LAIN[s]
        tampilkan("looseness", s)  # tidak error


def test_ringkas_siap_dipakai_laporan():
    r = ringkas("misalignment", "MERAH", 3.4)
    assert r["dugaan"] == "misalignment"
    assert r["status"] == "MERAH"
    assert r["rms_mm_s"] == 3.4
    assert isinstance(r["langkah"], list) and r["langkah"]


def test_jenis_tidak_dikenal_tidak_crash():
    assert checklist("kerusakan-asing") == checklist("normal")
    assert "Dugaan" in tampilkan("kerusakan-asing")