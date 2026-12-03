"""VibraCheck — deteksi dini masalah mesin dari getaran.

Bayangkan ini: sebuah mesin di bengkel mulai akan rusak (bearing aus, poros
tidak sejajar, baut kendor). Biasanya baru ketahuan setelah mesin mati total.

VibraCheck membaca getaran mesin lewat sensor, lalu menjawab:
  - Mesin masih SEHAT atau mulai BERMASALAH?
  - Kalau bermasalah, masalah jenis apa? (bearing / tidak seimbang / tidak sejajar / kendor)
  - Seberapa parah menurut standar ISO 10816?

Dibuat untuk PKL SMK Teknik Mesin. Tanpa dependency eksternal — hanya numpy.
"""

from .features import extract, rms, peak, crest_factor, kurtosis
from .iso10816 import zone, severity_label
from .lampu import baris, legenda, pesan, status_praktis
from .model import VibrationModel
from .simulate import simulate, FAULTS

__version__ = "0.2.0"
__all__ = [
    "extract", "rms", "peak", "crest_factor", "kurtosis",
    "zone", "severity_label",
    "baris", "legenda", "pesan", "status_praktis",
    "VibrationModel", "simulate", "FAULTS",
]