"""Tes status praktis (lampu lalu lintas).

Dijaga agar ambang tidak pernah bergeser diam-diam — orang yang membaca
PANDUAN-PRAKTEK.md mengandalkan angka yang sama di sini.
"""

import numpy as np

from vibracheck.lampu import (
    HIJAU,
    KUNING,
    MERAH,
    SIMPLE_THRESHOLDS,
    baris,
    lamp,
    legenda,
    pesan,
    status_praktis,
)


def test_status_praktis_ambang():
    assert status_praktis(0.0) == HIJAU
    assert status_praktis(1.79) == HIJAU
    # batas atas hijau masuk kuning
    assert status_praktis(SIMPLE_THRESHOLDS[0]) == KUNING
    assert status_praktis(2.0) == KUNING
    # batas kuning (2.8) masih kuning, di atasnya merah
    assert status_praktis(SIMPLE_THRESHOLDS[1]) == KUNING
    assert status_praktis(SIMPLE_THRESHOLDS[1] + 0.01) == MERAH
    assert status_praktis(10.0) == MERAH


def test_status_praktis_tidak_negatif():
    # sinyal kosong/rusa data jangan bikin crash
    assert status_praktis(-5.0) == HIJAU
    assert status_praktis(np.float64(3.0)) == MERAH


def test_lamp_dan_pesan_selalu_ada():
    for s in (HIJAU, KUNING, MERAH):
        assert lamp(s) in ("🟢", "🟡", "🔴")
        assert isinstance(pesan(s), str) and len(pesan(s)) > 5
    assert "HIJAU" in legenda()


def test_baris_baca_sederhana():
    b = baris(1.23, "normal", 0.95)
    assert "HIJAU" in b and "1.23 mm/s" in b and "normal (95%)" in b
    # tanpa info kerusakan tetap boleh
    assert "mm/s" in baris(4.0)


def test_baris_merah_untuk_getaran_besar():
    assert "MERAH" in baris(3.5, "looseness", 0.99)