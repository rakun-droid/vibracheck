"""Tes model & simulasi: model harus bisa membedakan kerusakan nyata
dari ketiadaan kerusakan, dan menolak menyatakan 'sehat' kalau jelas rusak.
"""

import numpy as np

from vibracheck.detect import analyze, build_model
from vibracheck.iso10816 import iso_summary, zone
from vibracheck.model import VibrationModel
from vibracheck.simulate import FAULTS, dataset, simulate

FS, RPM = 2000.0, 1500.0


def test_iso_zones_are_ordered():
    assert zone(0.5) == "A"
    assert zone(1.5) == "B"
    assert zone(2.5) == "C"
    assert zone(5.0) == "D"
    assert zone(0.0) == "A"
    assert zone(999) == "D"


def test_simulate_produces_all_faults():
    for fault in FAULTS:
        x = simulate(fault, 0.5, FS, RPM, 0.7, seed=3)
        assert x.ndim == 1 and len(x) > 500
        assert np.all(np.isfinite(x))


def test_regression_of_normal_and_unbalance_magnitude():
    # normal harus jauh lebih tenang daripada unbalance parah
    n = simulate("normal", 1.0, FS, RPM, 0.0, seed=1)
    u = simulate("unbalance", 1.0, FS, RPM, 1.0, seed=1)
    feats_n = analyze(n, FS, build_model(30, FS, RPM), RPM)
    feats_u = analyze(u, FS, build_model(30, FS, RPM), RPM)
    assert feats_n.rms_velocity_mm_s < feats_u.rms_velocity_mm_s


def test_model_separates_unbalance_and_misalignment():
    model = build_model(n_per_fault=50, fs=FS, rpm=RPM, seed=11)
    # misalignment punya energinya di 2x RPM, unbalance di 1x
    r1 = model.predict(simulate("unbalance", 1.0, FS, RPM, 0.9, seed=21), FS, RPM)
    r2 = model.predict(simulate("misalignment", 1.0, FS, RPM, 0.9, seed=22), FS, RPM)
    assert r1["fault"] == "unbalance"
    assert r2["fault"] == "misalignment"


def test_healthy_machine_is_not_reported_broken():
    """PENTING: mesin sehat tidak boleh diubah jadi 'BERMASALAH'."""
    model = build_model(n_per_fault=50, fs=FS, rpm=RPM, seed=5)
    for i in range(5):
        r = analyze(simulate("normal", 1.0, FS, RPM, 0.0, seed=100 + i), FS, model, RPM)
        assert r.status in ("SEHAT", "PERLU DICEK"), f"status tak wajar: {r.status}"


def test_broken_machine_is_reported():
    model = build_model(n_per_fault=50, fs=FS, rpm=RPM, seed=5)
    for fault in ("unbalance", "misalignment", "looseness"):
        r = analyze(simulate(fault, 1.0, FS, RPM, 0.9, seed=7), FS, model, RPM)
        assert r.status == "BERMASALAH", f"{fault} seharusnya bermasalah, dapat {r.status}"
        assert r.fault == fault, f"{fault} salah terdeteksi sebagai {r.fault}"


def test_rule_based_diagnosis_gives_reasons():
    model = build_model(n_per_fault=30, fs=FS, rpm=RPM)
    r = analyze(simulate("bearing_fault", 1.0, FS, RPM, 0.9, seed=9), FS, model, RPM)
    assert len(r.notes) >= 1


def test_dataset_shape():
    rows = dataset(n_per_fault=5, duration_s=0.5, fs=FS, rpm=RPM)
    assert len(rows) == 5 * len(FAULTS)
    assert {r["fault"] for r in rows} == set(FAULTS)


def test_model_can_be_built_from_raw_signals():
    sigs = [simulate(f, 0.5, FS, RPM, 0.8, seed=i) for i, f in enumerate(FAULTS)]
    m = VibrationModel()
    m.fit(sigs, list(FAULTS), FS, RPM)
    out = m.predict(sigs[0], FS, RPM)
    assert out["fault"] in FAULTS
    assert 0.0 <= out["confidence"] <= 1.0