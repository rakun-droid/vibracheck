"""Baca data dari ESP32 / Arduino lewat port serial.

Bagian ini OPSIONAL — tanpa hardware, gunakan `demo` atau `analyze-csv`.
Import `serial` ditunda supaya paket tetap jalan meski pustaka belum ada.

Protocol firmware (lihat firmware/esp32_getaran/esp32_getaran.ino):
  baris CSV per sampel: "ax,ay,az" dalam satuan g
  satu rekaman dipisahkan baris "#WINDOW"
"""

from __future__ import annotations

import sys

import numpy as np


def serial_available() -> bool:
    try:
        import serial  # noqa: F401

        return True
    except ImportError:
        return False


def read_block(port: str = "/dev/ttyUSB0", baud: int = 115200, max_samples: int = 2000, fs: float = 2000.0) -> np.ndarray:
    """Baca satu blok getaran dari port serial (sumbu Z)."""
    if not serial_available():
        raise RuntimeError(
            "pustaka pyserial belum terpasang. Jalankan: pip install pyserial\n"
            "Atau pakai mode tanpa hardware: python -m vibracheck demo"
        )
    import serial

    ser = serial.Serial(port, baud, timeout=2.0)
    xs: list[float] = []
    try:
        while len(xs) < max_samples:
            line = ser.readline().decode("utf-8", "replace").strip()
            if not line:
                continue
            if line.startswith("#"):
                break
            parts = line.split(",")
            if len(parts) < 3:
                continue
            xs.append(float(parts[2]))  # sumbu Z (arah getaran vertikal)
    finally:
        ser.close()
    if not xs:
        raise RuntimeError("tidak ada data terbaca dari serial — cek kabel & firmware")
    return np.array(xs, dtype=float)


def from_csv(path: str, columns: tuple[int, ...] = (0,)) -> np.ndarray:
    """Baca sinyal dari CSV (kolom = ax,ay,az,...) tanpa pandas."""
    data = np.loadtxt(path, delimiter=",", skiprows=1)
    if data.ndim == 1:
        data = data.reshape(-1, 1)
    return data[:, list(columns)]


if __name__ == "__main__":  # pragma: no cover
    print(read_block(*sys.argv[1:]))