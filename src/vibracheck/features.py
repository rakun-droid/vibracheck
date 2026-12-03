"""Ekstraksi fitur getaran — bagian "sains"-nya.

Fitur yang dipakai adalah fitur yang benar-benar dipakai teknik mesin
untuk mendiagnosa mesin, bukan angka sembarangan:

  RMS velocity   : besarnya getaran menurut ISO 10816/20816 (mm/s)
  Peak           : puncak amplitudo
  Crest factor   : peak / RMS — naik kalau ada benturan (ciri bearing rusak)
  Kurtosis       : "ketajaman" distribusi — naik kalau ada benturan periodik
  Frekuensi dominan: dari FFT — 1x RPM = tidak seimbang, 2x = tidak sejajar
  Energi spektral: proporsi energi di tiap pita frekuensi

Semua fungsi menerima array numpy 1-D beserta sample rate.
"""

from __future__ import annotations

import numpy as np


# -------------------------------------------------------------------- dasar
def rms(x: np.ndarray) -> float:
    """Root Mean Square — nilai efektif getaran."""
    x = np.asarray(x, dtype=float)
    return float(np.sqrt(np.mean(x * x)))


def peak(x: np.ndarray) -> float:
    """Amplitudo puncak (nilai absolut maksimum)."""
    return float(np.max(np.abs(np.asarray(x, dtype=float))))


def crest_factor(x: np.ndarray) -> float:
    """Rasio puncak / RMS.

    Getaran sinusoidal murni ≈ 1.41. Naik (4–6+) menandakan ada bentukan
    periodik — ciri umum bearing yang mulai rusak.
    """
    r = rms(x)
    return float(peak(x) / r) if r > 1e-12 else 0.0


def kurtosis(x: np.ndarray) -> float:
    """Kurtosis (excess). Distribusi normal = 0.

    > 3–4 menandakan bentukan tajam berulang: indikasi bearing rusak.
    """
    x = np.asarray(x, dtype=float)
    mu = x.mean()
    var = x.var()
    if var <= 1e-18:
        return 0.0
    return float(np.mean(((x - mu) ** 4)) / (var * var) - 3.0)


def _detrend(x: np.ndarray) -> np.ndarray:
    """Buang rata-rata (DC) supaya integrasi tidak melenceng."""
    return x - np.mean(x)


# ------------------------------------------------------- kecepatan (mm/s)
def accel_to_velocity(x: np.ndarray, fs: float, band: tuple[float, float] = (10.0, 1000.0)) -> np.ndarray:
    """Konversi percepatan (satuan bebas) ke kecepatan getaran (satua sama/detik).

    v = integral(a dt), dihitung dengan trapesium. Hasilnya lalu dibatasi
    pita 10 Hz – 1 kHz sesuai praktik monitoring mesin (ISO 20816), supaya
    komponen sangat lambat (offset sensor) dan sangat cepat (derau) tidak
    ikut mengacaukan nilai RMS.
    """
    x = _detrend(np.asarray(x, dtype=float))
    dt = 1.0 / fs
    v = np.zeros_like(x)
    v[1:] = np.cumsum(0.5 * (x[1:] + x[:-1]) * dt)
    return bandpass(v, fs, band)


def bandpass(x: np.ndarray, fs: float, band: tuple[float, float]) -> np.ndarray:
    """Filter pita sederhana via FFT (numpy saja, tanpa scipy)."""
    n = len(x)
    if n < 8:
        return x
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    lo, hi = band
    mask = (freqs >= max(lo, fs / n)) & (freqs <= hi)
    spec[~mask] = 0.0
    return np.fft.irfft(spec, n=n)


# ----------------------------------------------------------- domain frekuensi
def spectrum(x: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """Spektrum amplitudo satu sisi (freqs, magnitudes)."""
    x = _detrend(np.asarray(x, dtype=float))
    n = len(x)
    spec = np.abs(np.fft.rfft(x)) / (n / 2)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    return freqs, spec


def dominant_frequency(x: np.ndarray, fs: float, min_hz: float = 5.0) -> float:
    """Frekuensi dengan energi terbesar (Hz).

    min_hz mengabaikan komponen sangat rendah yang biasanya cuma offset.
    """
    freqs, spec = spectrum(x, fs)
    masked = np.where(freqs >= min_hz, spec, -np.inf)
    if not np.isfinite(masked).any():
        return 0.0
    return float(freqs[int(np.argmax(masked))])


def band_energy(x: np.ndarray, fs: float, band: tuple[float, float]) -> float:
    """Proporsi energi di dalam pita frekuensi tertentu (0..1)."""
    freqs, spec = spectrum(x, fs)
    lo, hi = band
    total = float(np.sum(spec * spec))
    if total <= 1e-18:
        return 0.0
    inband = np.sum((spec * spec)[(freqs >= lo) & (freqs <= hi)])
    return float(inband / total)


def spectral_centroid(x: np.ndarray, fs: float) -> float:
    """'Pusat massa' spektrum (Hz) — naik kalau getaran makin 'tajam/tinggi'."""
    freqs, spec = spectrum(x, fs)
    denom = float(np.sum(spec))
    if denom <= 1e-18:
        return 0.0
    return float(np.sum(freqs * spec) / denom)


# ------------------------------------------------------------------- paket
def extract(x: np.ndarray, fs: float, rpm: float | None = None) -> dict[str, float]:
    """Ekstrak seluruh fitur menjadi satu dict, siap dipakai model/CLI.

    x  : percepatan (satuan apa pun konsisten, mis. g)
    fs : sample rate (Hz)
    rpm: putaran mesin (revolusi per menit) — kalau ada, fitur per-
         order (1x, 2x, 3x RPM) ikut dihitung, ini kunci diagnosa
    """
    x = np.asarray(x, dtype=float)
    v = accel_to_velocity(x, fs)
    dt_dom = dominant_frequency(x, fs)
    feats: dict[str, float] = {
        "rms_velocity_mm_s": rms(v) * 1000.0,   # integral percepatan -> mm/s (skala)
        "rms_accel": rms(x),
        "peak": peak(x),
        "crest_factor": crest_factor(v),
        "kurtosis": kurtosis(x),
        "dominant_hz": dt_dom,
        "spectral_centroid_hz": spectral_centroid(x, fs),
        "energy_low": band_energy(x, fs, (5.0, 100.0)),
        "energy_mid": band_energy(x, fs, (100.0, 500.0)),
        "energy_high": band_energy(x, fs, (500.0, fs / 2.2)),
    }

    # --- fitur per-order (paling informatif untuk diagnosa) ---
    if rpm and rpm > 0:
        f1 = rpm / 60.0
        feats["harmonic_1x"] = band_energy(x, fs, (max(1.0, f1 * 0.9), f1 * 1.1))
        feats["harmonic_2x"] = band_energy(x, fs, (max(1.0, f1 * 2 * 0.9), f1 * 2 * 1.1))
        feats["harmonic_3x"] = band_energy(x, fs, (max(1.0, f1 * 3 * 0.9), f1 * 3 * 1.1))
        feats["order_of_dominant"] = dt_dom / f1
    else:
        for k in ("harmonic_1x", "harmonic_2x", "harmonic_3x", "order_of_dominant"):
            feats[k] = float("nan")
    return feats