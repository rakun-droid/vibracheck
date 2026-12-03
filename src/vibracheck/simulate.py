"""Sintesis data getaran mesin — supaya VibraCheck bisa diuji
TANPA hardware dulu (penting: Anda bisa demo besok, meski sensor belum ada).

Model getaran sederhana tapi berpijak fisika nyata:

  x(t) = sum_k A_k · sin(2π f_k t + φ_k) + derau

Tiap jenis kerusakan menambah komponen frekuensi khasnya:
  normal      : derau broadband kecil, tanpa komponen kuat
  unbalance   : komponen kuat di 1× RPM (tidak seimbang)
  misalignment: komponen kuat di 2× RPM (poros tidak sejurus)
  bearing     : bentukan periodik: kurtosis & crest factor naik,
                energi tinggi di 500–1500 Hz
  looseness   : seri harmonik 1×,2×,3×,5× + bentukan (baut kendor)
"""

from __future__ import annotations

import numpy as np

FAULTS = ("normal", "unbalance", "misalignment", "bearing_fault", "looseness")


def _sin(freq: float, fs: float, n: int, amp: float, phase: float = 0.0) -> np.ndarray:
    t = np.arange(n) / fs
    return amp * np.sin(2.0 * np.pi * freq * t + phase)


def simulate(
    fault: str = "normal",
    duration_s: float = 1.0,
    fs: float = 2000.0,
    rpm: float = 1500.0,
    severity: float = 1.0,
    noise: float = 0.05,
    seed: int | None = None,
) -> np.ndarray:
    """Buat satu rekaman getaran (percepatan) untuk jenis kerusakan tertentu.

    severity : 0.0..1.0 — 0 = hampir normal, 1 = jelas rusak
    rpm      : putaran mesin (rev/menit). Komponen kerusakan dikaitkan ke RPM nyata.
    """
    if fault not in FAULTS:
        raise ValueError(f"jenis kerusakan '{fault}' tidak dikenal. Pilihan: {', '.join(FAULTS)}")
    rng = np.random.default_rng(seed)
    n = int(duration_s * fs)
    f1 = rpm / 60.0
    x = np.zeros(n)

    # dasar: selalu ada "getaran rotor" kecil meski sehat
    x += _sin(f1, fs, n, 0.15)

    if fault == "unbalance":
        x += _sin(f1, fs, n, 0.9 * severity)
        x += _sin(2 * f1, fs, n, 0.20 * severity)

    elif fault == "misalignment":
        x += _sin(2 * f1, fs, n, 0.85 * severity)
        x += _sin(f1, fs, n, 0.35 * severity)
        x += _sin(3 * f1, fs, n, 0.15 * severity)

    elif fault == "bearing_fault":
        # bentukan berkala — tinggi freq, jeda pendek (impact train)
        for _ in range(int(40 * severity)):
            start = int(rng.integers(0, max(2, n - 400)))
            burst = rng.normal(0, 3.2 * severity, 60)
            decay = np.exp(-np.arange(60) / 8.0)
            x[start : start + 60] += burst * decay
        x += _sin(f1, fs, n, 0.2 * severity)

    elif fault == "looseness":
        for order in (1, 2, 3, 5, 7):
            x += _sin(order * f1, fs, n, (0.45 / order) * severity)
        x += 0.4 * severity * np.clip(_sin(f1, fs, n, 1.0), -0.35, 0.35)  # dipotong: khas kendur

    # derau selalu ada (bearing, gesekan, listrik)
    x += rng.normal(0.0, noise * (1.0 + severity), n)
    return x


def dataset(
    n_per_fault: int = 40,
    duration_s: float = 1.0,
    fs: float = 2000.0,
    rpm: float = 1500.0,
    seed: int = 0,
) -> list[dict]:
    """Buat himpunan data latih: 40 blok per jenis kerusakan.

    Severity diacak supaya model belajar mengenali kerusakan ringan sampai parah.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for fault in FAULTS:
        sev_lo, sev_hi = (0.0, 0.05) if fault == "normal" else (0.25, 1.0)
        for _ in range(n_per_fault):
            s = float(rng.uniform(sev_lo, sev_hi))
            rows.append(
                {
                    "fault": fault,
                    "severity": round(s, 4),
                    "signal": simulate(fault, duration_s, fs, rpm, s, seed=int(rng.integers(1 << 30))),
                }
            )
    return rows