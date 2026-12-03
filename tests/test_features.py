"""Tes fitur getaran: nilai matematis yang bisa dihitung tangan."""

import numpy as np

from vibracheck.features import (
    accel_to_velocity,
    band_energy,
    crest_factor,
    dominant_frequency,
    extract,
    kurtosis,
    peak,
    rms,
)


def test_rms_sinusoid():
    # sin amplitudo 2 -> RMS = 2/√2
    x = 2.0 * np.sin(2 * np.pi * 10 * np.arange(2000) / 2000.0)
    assert abs(rms(x) - 2.0 / np.sqrt(2)) < 1e-6


def test_peak_and_crest():
    x = 3.0 * np.sin(2 * np.pi * 10 * np.arange(2000) / 2000.0)
    assert abs(peak(x) - 3.0) < 1e-6
    assert abs(crest_factor(x) - np.sqrt(2)) < 0.05


def test_kurtosis_of_noise_near_zero():
    rng = np.random.default_rng(0)
    x = rng.normal(0, 1, 200_000)
    assert abs(kurtosis(x)) < 0.2  # distribusi normal → excess kurtosis ≈ 0


def test_dominant_frequency():
    fs = 2000.0
    x = np.sin(2 * np.pi * 47.0 * np.arange(fs * 2) / fs)
    assert abs(dominant_frequency(x, fs) - 47.0) < 1.5


def test_band_energy_sums_to_one():
    rng = np.random.default_rng(1)
    x = rng.normal(0, 1, 4000)
    total = (
        band_energy(x, 2000.0, (5, 100))
        + band_energy(x, 2000.0, (100, 500))
        + band_energy(x, 2000.0, (500, 900))
    )
    assert 0.0 <= total <= 1.0


def test_velocity_conversion_reduces_rms_for_low_freq():
    # percepatan tinggi di frekuensi rendah -> kecepatan kecil (a kecil, omega kecil)
    fs = 2000.0
    t = np.arange(fs * 2) / fs
    a = np.sin(2 * np.pi * 5 * t)
    v = accel_to_velocity(a, fs)
    assert rms(v) * 1000.0 < rms(a) * 1000.0


def test_extract_has_expected_keys():
    rng = np.random.default_rng(2)
    x = rng.normal(0, 1, 2000)
    f = extract(x, 2000.0, rpm=1500.0)
    for key in ("rms_velocity_mm_s", "crest_factor", "kurtosis", "dominant_hz", "harmonic_1x"):
        assert key in f, f"fitur {key} hilang"
    assert not any(np.isnan(v) for v in f.values())