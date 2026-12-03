"""Model klasifikasi getaran — ditulis dari nol, hanya numpy.

Dipakai Gaussian Naive Bayes sederhana: untuk tiap fitur dan tiap kelas,
model menghitung rata-rata dan varians, lalu menentukan kelas mana yang
paling mungkin menghasilkan angka fitur yang diamati.

Kenapa ditulis sendiri dan tidak pakai scikit-learn?
  1. Supaya bisa jalan di komputer sekolah tanpa pip install
  2. Supaya bisa dibaca dan dipahami — logikanya cuma ~30 baris
  3. Supaya siswa bisa mengubahnya sendiri (mis. jadi k-NN)
"""

from __future__ import annotations

import numpy as np


class VibrationModel:
    """Klasifikasi jenis kerusakan mesin dari fitur getaran."""

    def __init__(self) -> None:
        self.classes_: list[str] = []
        self.mean_: dict[str, np.ndarray] = {}
        self.var_: dict[str, np.ndarray] = {}
        self.prior_: dict[str, float] = {}
        self.feature_names: list[str] = []
        self.scaling_: tuple[np.ndarray, np.ndarray] | None = None  # (mean, std)
        # keterangan model — penting biat orang tahu model ini dari data siapa
        self.meta: dict[str, object] = {
            "sumber": "simulasi",     # simulasi | rekaman-sendiri
            "fs": 0.0,
            "rpm": 0.0,
            "n_sampel": 0,
            "akurasi": None,
            "dibuat": "",
        }

    # ---------------------------------------------------------------- latih
    def fit(self, signals: list[np.ndarray], labels: list[str], fs: float, rpm: float | None = None) -> None:
        """Latih dari daftar sinyal beserta labelnya."""
        from .features import extract

        feats = [extract(s, fs, rpm) for s in signals]
        self.feature_names = sorted(feats[0].keys())
        X = np.array(
            [[f[k] for k in self.feature_names] for f in feats], dtype=float
        )
        X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)

        # standardisasi: supaya fitur berskala besar (mis. Hz) tidak mendominasi
        self.scaling_ = (X.mean(axis=0), X.std(axis=0) + 1e-9)
        Xs = (X - self.scaling_[0]) / self.scaling_[1]

        self.classes_ = sorted(set(labels))
        y = np.asarray(labels)
        n_total = len(labels)
        for cls in self.classes_:
            Xc = Xs[y == cls]
            self.mean_[cls] = Xc.mean(axis=0)
            # Variance smoothing: kelas 'normal' punya varian sangat kecil, dan
            # Gaussian NB akan menghukum ekstrem (nilai -log-L besar) begitu ada
            # angka yang sedikit berbeda. Tanpa floor, sampel sehat salah
            # diklasifikasi sebagai kerusakan. 0.05 dipilih karena data sudah
            # distandarkan (varian total ≈ 1), jadi 0.05 masih ketat.
            self.var_[cls] = np.maximum(Xc.var(axis=0), 0.05)
            self.prior_[cls] = float(Xc.shape[0]) / n_total
        self.meta.update({
            "sumber": "simulasi",
            "fs": float(fs or 0.0),
            "rpm": float(rpm or 0.0),
            "n_sampel": int(n_total),
        })
        return self

    # -------------------------------------------------- simpan / muat model
    def simpan(self, path, meta: dict[str, object] | None = None) -> None:
        """Simpan model ke JSON (tanpa pickle: aman dibuka & diperiksa manusia).

        Kenapa JSON bukan pickle: berkas laporan bisa dibaca guru/pembimbing
        tanpa menjalankan Python, dan tidak berisiko eksekusi kode sembarangan.
        """
        import json
        from datetime import datetime
        from pathlib import Path

        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if meta:
            self.meta.update(meta)
        self.meta.setdefault("dibuat", "")
        if not self.meta.get("dibuat"):
            self.meta["dibuat"] = datetime.now().isoformat(timespec="seconds")
        payload = {
            "meta": self.meta,
            "classes": self.classes_,
            "feature_names": self.feature_names,
            "mean": {c: [float(v) for v in self.mean_[c]] for c in self.classes_},
            "var": {c: [float(v) for v in self.var_[c]] for c in self.classes_},
            "prior": {c: float(self.prior_[c]) for c in self.classes_},
            "scaling": (
                [float(v) for v in self.scaling_[0]],
                [float(v) for v in self.scaling_[1]],
            ) if self.scaling_ is not None else None,
        }
        Path(path).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    @classmethod
    def muat(cls, path) -> "VibrationModel":
        """Muat model yang sudah dilatih (hasil `latih`)."""
        import json
        from pathlib import Path

        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(
                f"model belum ada: {p}\n"
                "Latih dulu: python -m vibracheck latih"
            )
        data = json.loads(p.read_text(encoding="utf-8"))
        m = cls()
        m.classes_ = list(data["classes"])
        m.feature_names = list(data["feature_names"])
        m.mean_ = {c: np.array(v, dtype=float) for c, v in data["mean"].items()}
        m.var_ = {c: np.array(v, dtype=float) for c, v in data["var"].items()}
        m.prior_ = {c: float(v) for c, v in data["prior"].items()}
        if data["scaling"]:
            m.scaling_ = (
                np.array(data["scaling"][0], dtype=float),
                np.array(data["scaling"][1], dtype=float),
            )
        m.meta.update(data.get("meta", {}))
        return m

    # ------------------------------------------------------------- prediksi
    def _log_likelihood(self, x: np.ndarray, cls: str) -> float:
        m, v = self.mean_[cls], self.var_[cls]
        return float(-0.5 * np.sum(np.log(2 * np.pi * v) + (x - m) ** 2 / v))

    def predict(self, signal: np.ndarray, fs: float, rpm: float | None = None) -> dict[str, object]:
        """Peringkasannya: kelas, keyakinan, dan skor semua kelas."""
        from .features import extract

        f = extract(signal, fs, rpm)
        x = np.array([f[k] for k in self.feature_names], dtype=float)
        x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
        x = (x - self.scaling_[0]) / self.scaling_[1]

        scores = {c: self._log_likelihood(x, c) + np.log(self.prior_[c]) for c in self.classes_}
        # softmax -> probabilitas
        mx = max(scores.values())
        exps = {c: np.exp(v - mx) for c, v in scores.items()}
        tot = sum(exps.values())
        probs = {c: float(v / tot) for c, v in exps.items()}

        # ---- seberapa "jauh" data ini dari semua kelas yang pernah dilihat ----
        # Ini penting: Naive Bayes SELALU memilih yang terbaik dari yang dia
        # kenal. Kalau mesin mengalami kerusakan yang belum pernah direkam,
        # dia tetap akan menyebut nama kelas lama dengan percaya diri.
        # 'jarak' dipakai untuk menandai kasus seperti itu.
        jarak = min(
            float(np.sqrt(np.mean(((x - self.mean_[c]) ** 2) / self.var_[c])))
            for c in self.classes_
        )

        ranked = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)
        return {
            "fault": ranked[0][0],
            "confidence": round(ranked[0][1], 4),
            "probabilities": {c: round(p, 4) for c, p in ranked},
            "runner_up": ranked[1][0] if len(ranked) > 1 else None,
            "jarak": round(jarak, 3),
        }

    # ---------------------------------------------------------- diagnosa rule
    @staticmethod
    def rule_based_diagnosis(feats: dict[str, float]) -> list[str]:
        """Diagnosa berbasis aturan teknik (bukan ML) — dipakai sebagai
        penjelasan: 'kenapa' model memutuskan demikian.

        Aturan ini heuristik umum diagnostik getaran, bukan jaminan.
        """
        notes: list[str] = []
        cf = feats.get("crest_factor", 0.0)
        ku = feats.get("kurtosis", 0.0)
        eh = feats.get("energy_high", 0.0)
        h1 = feats.get("harmonic_1x", 0.0)
        h2 = feats.get("harmonic_2x", 0.0)
        h3 = feats.get("harmonic_3x", 0.0)
        dom = feats.get("dominant_hz", 0.0)

        if cf > 5.0 or ku > 3.5:
            notes.append(
                f"Crest factor {cf:.2f} / kurtosis {ku:.2f} tinggi → cek bearing/roda gigi (bentukan)"
            )
        if h1 > 0.35 and h1 >= h2:
            notes.append("Energi terkonsentrasi di 1× RPM → cek ketidakseimbangan (unbalance)")
        if h2 > 0.3 and h2 > h1:
            notes.append("Energi di 2× RPM → cek keselarasan poros (misalignment)")
        if max(h1, h2, h3) > 0.5 and min(h1, h2, h3) > 0.12:
            notes.append("Banyak armonik → cek baut kendor/looseness atau gesekan")
        if eh > 0.25 and cf <= 5.0:
            notes.append("Energi tinggi di 500+ Hz → mungkin pelumasan kurang atau gesekan")
        if dom > 0 and dom < 20:
            notes.append(f"Frekuensi dominan sangat rendah ({dom:.1f} Hz) → mungkin masalah getaran struktur/rangka")
        if not notes:
            notes.append("Tidak ada pola khas pada fitur — getaran tampak normal")
        return notes