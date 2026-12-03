"""Perekam & pengelola data getaran SENDIRI (bukan simulasi).

Kenapa modul ini ada
--------------------
Model bawaan dilatih dari data simulasi. Bagus untuk demo, tapi mesin di
bengkel kamu punya karakter getaran sendiri — kecepatan, usia, cara dipasang,
lantainya. Jadi alat harus bisa belajar dari mesin yang benar-benar diukur.

Alur kerja (satu kali di awal PKL, lalu bertambah tiap minggu):

    rekam/ekspor CSV  →  python -m vibracheck data tambah berkas.csv --label normal
                      →  python -m vibracheck data list     (lihat apa yang kurang)
                      →  python -m vibracheck latih         (latih dari data sendiri)
                      →  python -m vibracheck analyze/bandingkan  (otomatis pakai model sendiri)

Format CSV yang diterima
------------------------
 Fleksibel, karena data bisa datang dari mana saja:
   - aplikasi getarannya ponsel (biasanya: time,ax,ay,az)
   - export alat ukur sekolah
   - keluaran ESP32 (`ax,ay,az` per baris)
 Pemisah kolom dideteksi otomatis (`,`, `;`, tab, atau spasi).
 Baris pertama yang huruf (header) dilewati.
 Kalau ada 3 sumbu, default dihitung sebagai MAGNITUDO:
     sqrt(ax^2 + ay^2 + az^2)   → tidak peduli posisi sensornya dipasang.

Kejujuran yang dijaga modul ini:
   - kalau data terlalu sedikit untuk dilatih, ia BILANG itu dan tidak
     berpura-pura pintar (lihat `latih`).
   - akurasi dihitung dengan memisahkan REKAMAN, bukan potongan-potongan dari
     satu rekaman yang sama — supaya angka tidak berlebihan.
"""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import unicodedata
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path

DIR = Path(os.environ.get("VIBRACHECK_HOME", Path.home() / ".local" / "share" / "vibracheck"))
DATA_DIR = DIR / "data"
MANIFEST = DIR / "rekaman.json"

# label yang dimengerti sistem. Boleh ditambah sendiri lewat berkas manifest,
# tapi daftar ini yang dipakai validasi awal.
LABEL_DAFTAR = ("normal", "unbalance", "misalignment", "bearing_fault", "looseness")

# batas minimum — kalau kurang, `latih` menolak dan menyebut yang kurang.
MIN_SAMPEL_PER_LABEL = 5
MIN_LABEL = 2

DELIMITERS = (",", ";", "\t", " ")

# Satuan percepatan yang umum ditemui di ekspor CSV. Semua data latih
# DINORMALKAN ke m/s² supaya tidak ada campuran satuan.
# Kenapa penting: kalau satu berkas dalam 'g' dan yang lain dalam 'm/s²',
# model akan belajar perbandingan yang salah (beda 9,81 kali) bukan perbedaan
# kondisi mesin.
SATUAN_FAKTOR = {
    "g": 9.80665,      # aplikasi ponsel & MPU6050/ESP32 biasanya keluarkan 'g'
    "ms2": 1.0,        # m/s² (alat ukur teknik umum)
    "biar": 1.0,       # satuan tak diketahui — diingatkan ke user
}


def konversi(sinyal, satuan: str):
    """Normalkan sinyal ke m/s². Satuan tak dikenal → tidak dikonversi (dan diperingatkan)."""
    import numpy as np

    f = float(SATUAN_FAKTOR.get((satuan or "biar").strip().lower(), 1.0))
    return np.asarray(sinyal, dtype=float) * f


# ---------------------------------------------------------------- pembaca CSV
def _baris_angka(path: Path, delim: str | None = None) -> list[list[float]]:
    """Kembalikan baris-baris yang semuanya angka (header & baris kosong dibuang)."""
    teks = path.read_text(encoding="utf-8", errors="replace")
    if delim is None:
        # deteksi dari baris pertama yang tidak kosong
        for raw in teks.splitlines():
            if not raw.strip():
                continue
            hitung = {d: raw.count(d) for d in DELIMITERS if d != " "}
            if hitung and max(hitung.values()) > 0:
                # delimiter yang paling sering muncul
                delim = max(hitung, key=lambda k: hitung[k])
                if delim == " " and "\t" in teks:
                    delim = "\t"
            else:
                delim = " "
            break
    rows: list[list[float]] = []
    for raw in teks.splitlines():
        s = raw.strip()
        if not s:
            continue
        parts = [p.strip().strip('"').strip("'") for p in re.split(re.escape(delim) if delim != " " else r"\s+", s) if p.strip()]
        if len(parts) < 1:
            continue
        try:
            vals = [float(p.replace(",", ".")) for p in parts]
        except ValueError:
            continue  # header / baris dengan teks
        rows.append(vals)
    return rows


def _kolom_waktu(data) -> int | None:
    """Cari kolom yang terlihat seperti waktu (naik rapi, langkah hampir sama).

    Kenapa perlu: banyak ekspor CSV (ponsel, osiloskop, alat ukur sekolah)
    menaruh kolom waktu di depan. Kalau tidak dikenali, hitungan magnitudo
    akan memakai angka waktu sebagai salah satu sumbu — hasilnya jadi sampah.
    """
    import numpy as np

    if data.shape[1] < 2:
        return None
    for c in range(min(data.shape[1], 4)):
        col = data[:, c]
        if not np.all(np.isfinite(col)):
            continue
        d = np.diff(col)
        d = d[d != 0]
        if len(d) < 5 or np.any(d <= 0):
            continue
        med = float(np.median(d))
        # langkah harus rapi: hampir semua selisih sama
        rapi = float(np.mean(np.abs(d - med) <= max(abs(med) * 0.05, 1e-9)))
        if rapi > 0.9:
            return c
    return None


def _fs_dari_waktu(data, kolom: int) -> float | None:
    """Turunkan sample rate dari kolom waktu (jauh lebih baik daripada menebak)."""
    import numpy as np

    col = data[:, kolom]
    d = np.diff(col)
    d = d[d != 0]
    if len(d) < 5:
        return None
    med = float(np.median(d))
    return round(1.0 / med, 6) if med > 0 else None


def baca_csv(path: str | Path, sumbu: str | int = "magnitudo", fs: float | None = None) -> tuple[np.ndarray, float]:
    """Baca berkas CSV jadi sinyal percepatan (satuan bebas, konsisten saja).

    `sumbu`:
      - "magnitudo"  → sqrt(ax²+ay²+az²), kolom waktu dideteksi & dilewati
      - angka        → indeks kolom SUMBU (bukan kolom berkas) setelah
                       kolom waktu dilewati. `0` = sumbu pertama.
    """
    import numpy as np

    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"berkas tidak ada: {p}")
    rows = _baris_angka(p)
    if not rows:
        raise ValueError(f"{p.name}: tidak ada baris angka terbaca — cek format berkas")

    lebar = max(len(r) for r in rows)
    data = np.zeros((len(rows), lebar), dtype=float)
    for i, r in enumerate(rows):
        data[i, : len(r)] = r

    kolom_wkt = _kolom_waktu(data)
    if kolom_wkt is not None:
        axes = np.delete(data, kolom_wkt, axis=1)
        fs_baru = _fs_dari_waktu(data, kolom_wkt)
    else:
        axes = data
        fs_baru = None

    if isinstance(sumbu, str) and sumbu.strip().lower() == "magnitudo":
        if axes.shape[1] < 3:
            raise ValueError(
                f"{p.name}: setelah kolom waktu dilewati cuma ada {axes.shape[1]} "
                "kolom sumbu, tidak bisa hitung magnitudo (butuh 3 sumbu).\n"
                "Pakai --sumbu 0/1/2 untuk memilih satu sumbu."
            )
        sig = np.sqrt((axes[:, :3] ** 2).sum(axis=1))
    else:
        try:
            idx = int(sumbu)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"--sumbu harus angka atau 'magnitudo', bukan '{sumbu}'"
            ) from exc
        if idx < 0 or idx >= axes.shape[1]:
            raise ValueError(
                f"{p.name}: sumbu {idx} tidak ada (ada {axes.shape[1]} kolom sumbu "
                f"setelah kolom waktu dilewati)"
            )
        sig = axes[:, idx]

    if fs is None:
        fs = fs_baru if fs_baru else tebak_fs(len(sig), p)
    elif fs_baru and abs(fs_baru - fs) / fs > 0.02:
        # user salah isi fs — beri tahu, jangan diam-diam pakai
        print(f"  catatan: {p.name} --fs {fs:.0f} Hz, tapi kolom waktu di berkas "
              f"menunjukkan {fs_baru:.0f} Hz. Memakai {fs:.0f} Hz.")

    return sig, float(fs)


def tebak_fs(n: int, path: Path) -> float:
    """Kalau tidak ada kolom waktu dan user tidak memberi --fs: pakai 1000 Hz.

    Ini tebakan, bukan fakta — selalu sebutkan ke user supaya bisa dikoreksi
    dengan --fs kalau ternyata berbeda.
    """
    return 1000.0


# ------------------------------------------------------------------ potongan
def potong(sinyal, fs: float, detik: float = 2.0, tumpang: float = 0.5) -> list:
    """Potong rekaman panjang jadi beberapa jendela (tumpang tindih).

    Mengapa perlu: satu rekaman 30 detik = 1 sampel saja kalau dipakai utuh.
    Dipotong 2 detik × tumpang 50% → 30 sampel dari rekaman yang sama.
    """
    import numpy as np

    win = int(round(fs * detik))
    if win < 50:
        raise ValueError(f"jendela {detik}s @ {fs}Hz cuma {win} sampel — terlalu pendek")
    step = max(1, int(round(win * (1.0 - tumpang))))
    out = []
    for start in range(0, max(1, len(sinyal) - win + 1), step):
        chunk = sinyal[start:start + win]
        if len(chunk) < win:
            break
        out.append(np.asarray(chunk, dtype=float))
    return out


# ------------------------------------------------------------------ manifest
@dataclass
class Rekaman:
    label: str
    berkas: str
    mesin: str = "?"
    fs: float = 1000.0
    rpm: float = 0.0
    sumbu: str = "magnitudo"
    jendela_s: float = 2.0
    n_jendela: int = 0
    satuan: str = "g"
    catatan: str = ""
    asli: str = ""
    waktu: str = ""
    id: str = ""

    def __post_init__(self) -> None:
        if not self.waktu:
            self.waktu = datetime.now().isoformat(timespec="seconds")


def _waktu_stempel() -> str:
    """Stempel waktu presisi mikrodetik.

    Cukup penting: kalau cuma detik, dua rekaman yang ditambahkan berdekatan
    akan punya id yang sama dan data latih mereka tergabung — padahal harus
    terpisah supaya evaluasi (latih vs uji) tetap jujur.
    """
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def _id_unik(label: str, dipakai: set[str]) -> str:
    dasar = f"{label}-{_waktu_stempel()}"
    idd, n = dasar, 2
    while idd in dipakai:
        idd = f"{dasar}-{n}"
        n += 1
    return idd


def _amankan_nama(teks: str) -> str:
    t = unicodedata.normalize("NFKD", teks).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9._-]+", "-", t).strip("-").lower() or "rekaman"


def baca_manifest() -> list[Rekaman]:
    if not MANIFEST.exists():
        return []
    try:
        raw = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [Rekaman(**r) for r in raw]


def simpan_manifest(rows: list[Rekaman]) -> Path:
    DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(
        json.dumps([asdict(r) for r in rows], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return MANIFEST


def tambah(
    path: str | Path,
    label: str,
    mesin: str = "?",
    fs: float | None = None,
    rpm: float = 0.0,
    sumbu: str | int = "magnitudo",
    jendela_s: float = 2.0,
    satuan: str = "g",
    catatan: str = "",
) -> tuple[Rekaman, list[str]]:
    """Daftarkan satu berkas CSV sebagai data latih.

    Mengembalikan (entri, peringatan). Peringatan bukan error — tetap bisa
    dipakai, tapi user perlu tahu (mis. RPM tidak diisi).
    """
    import numpy as np

    label = (label or "").strip().lower()
    if label not in LABEL_DAFTAR:
        raise ValueError(
            f"label '{label}' tidak dikenal. Pilih salah satu: {', '.join(LABEL_DAFTAR)}\n"
            "Kalau kondisi mesinmu di luar daftar ini, tulis sendiri di berkas "
            f"{MANIFEST} (boleh, sistem tetap bisa)."
        )

    satuan = (satuan or "biar").strip().lower()
    if satuan not in SATUAN_FAKTOR:
        raise ValueError(
            f"satuan '{satuan}' tidak dikenal. Pilih: {', '.join(SATUAN_FAKTOR)}\n"
            "'biar' artinya saya tidak tahu satuannya (tidak dikonversi)."
        )

    sig, fs_pakai = baca_csv(path, sumbu=sumbu, fs=fs)
    sig = konversi(sig, satuan)          # normalkan ke m/s²
    windows = potong(sig, fs_pakai, detik=jendela_s)
    if not windows:
        raise ValueError(
            f"berkas terlalu pendek untuk jendela {jendela_s}s @ {fs_pakai}Hz "
            f"(cuma {len(sig)} sampel). Perbesar --jendela atau rekam lebih lama."
        )

    peringatan: list[str] = []
    if rpm <= 0:
        peringatan.append(
            "RPM tidak diisi → fitur 'harmonik putaran' tidak berguna. "
            "Isi --rpm kalau tahu putaran mesin (lihat spidometer/pulsa motor)."
        )
    if satuan == "biar":
        peringatan.append(
            "satuan 'biar' dipakai (tidak dikonversi). Semua rekaman harus pakai "
            "satuan yang sama, kalau tidak modelnya jadi ngawur."
        )
    elif any(r.satuan != satuan for r in baca_manifest()):
        peringatan.append(
            "campur satuan dengan rekaman lama — sudah dinormalkan otomatis ke m/s², "
            "aman asal tiap berkas memang benar satuannya."
        )
    if len(sig) / fs_pakai < 5:
        peringatan.append("rekaman sangat pendek; jumlah sampel latih jadi sedikit.")

    # salin berkas ke folder data supaya data asli tetap milik user
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rows_sebelum = baca_manifest()
    idd = _id_unik(label, {r.id for r in rows_sebelum})
    tujuan = DATA_DIR / f"{_amankan_nama(idd)}-{_amankan_nama(Path(path).name)}"
    shutil.copyfile(path, tujuan)

    entri = Rekaman(
        label=label,
        berkas=str(tujuan),
        mesin=mesin or "?",
        fs=fs_pakai,
        rpm=float(rpm or 0.0),
        sumbu=str(sumbu),
        satuan=satuan,
        jendela_s=float(jendela_s),
        n_jendela=len(windows),
        catatan=catatan,
        asli=str(path),
        id=idd,
    )
    simpan_manifest(rows_sebelum + [entri])
    return entri, peringatan


def hapus(idd: str) -> bool:
    rows = baca_manifest()
    baru = [r for r in rows if r.id != idd and r.id != idd.strip().lower()]
    if len(baru) == len(rows):
        return False
    for r in rows:
        if r not in baru:
            try:
                Path(r.berkas).unlink(missing_ok=True)
            except OSError:
                pass
    simpan_manifest(baru)
    return True


def statistik(rows: list[Rekaman] | None = None) -> dict[str, int]:
    rows = rows if rows is not None else baca_manifest()
    out: dict[str, int] = {}
    for r in rows:
        out[r.label] = out.get(r.label, 0) + max(1, r.n_jendela)
    return out


def mesin_terdaftar(rows: list[Rekaman] | None = None) -> list[str]:
    rows = rows if rows is not None else baca_manifest()
    return sorted({r.mesin for r in rows})


def dataset(rows: list[Rekaman] | None = None) -> tuple[list, list[str], list[str]]:
    """Muat semua rekaman jadi (sinyal, label, id_rekaman).

    `id_rekaman` dipakai untuk memisahkan data latih dan data uji per
    REKAMAN (bukan per potongan) supaya akurasi tidak berlebihan.
    """
    import numpy as np

    rows = rows if rows is not None else baca_manifest()
    sinyals: list = []
    labels: list[str] = []
    idds: list[str] = []
    for r in sorted(rows, key=lambda x: x.waktu):
        if not Path(r.berkas).exists():
            continue
        sig, fs = baca_csv(r.berkas, sumbu=r.sumbu, fs=r.fs)
        sig = konversi(sig, r.satuan)
        for w in potong(sig, r.fs or fs, detik=r.jendela_s):
            sinyals.append(w)
            labels.append(r.label)
            idds.append(r.id)
    return sinyals, labels, idds


def kelebihan(stat: dict[str, int] | None = None, min_sampel: int = MIN_SAMPEL_PER_LABEL) -> dict[str, list[str]]:
    """Laporan jujur: apa yang masih kurang sebelum boleh `latih`."""
    stat = stat if stat is not None else statistik()
    ada = [l for l, n in stat.items() if n >= min_sampel]
    kurang_n = [l for l, n in stat.items() if 0 < n < min_sampel]
    kosong = [l for l in LABEL_DAFTAR if l not in stat]
    return {"siap": ada, "kurang_banyak": kurang_n, "belum_ada": kosong}


def siap_latih(stat: dict[str, int] | None = None, min_sampel: int = MIN_SAMPEL_PER_LABEL) -> bool:
    stat = stat if stat is not None else statistik()
    return len([l for l, n in stat.items() if n >= min_sampel]) >= MIN_LABEL