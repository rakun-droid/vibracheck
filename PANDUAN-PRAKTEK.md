# PANDUAN PRAKTEK — 1 Halaman, Bisa Dicetak

> Tempel dekat mesin. Kalau lupa langkah, ulangi dari sini.

## Logika 3 angka (tanpa teori)

| Angka RMS | Arti | Tindakan |
|---|---|---|
| **di bawah 1,8 mm/s** | 🟢 HIJAU | Mesin sehat. Catat, selesai. |
| **1,8 – 2,8 mm/s** | 🟡 KUNING | Jangan bongkar. Catat, ukur lagi besok. |
| **di atas 2,8 mm/s** | 🔴 MERAH | Berhenti kalau bisa. Cek baut & oli. Lapor. |

Angka ini = **kecepatan getaran**, bukan suara, bukan "rasa bergetar".

---

## Siklus harian (3 menit per mesin)

```
┌──────────────────────────────────────────────────────────────┐
│  PAGI (pertama kali mesin itu dikenali)                       │
│    python -m vibracheck rekam 'Nama Mesin'                    │
├──────────────────────────────────────────────────────────────┤
│  SETIAP SATUAN WAKTU (besok, lusa, dst)                    │
│    python -m vibracheck bandingkan 'Nama Mesin'               │
├──────────────────────────────────────────────────────────────┤
│  LIHAT SEMUA YANG SUDAH DICATAT                               │
│    python -m vibracheck baseline                               │
└──────────────────────────────────────────────────────────────┘
```

Kalau `bandingkan` bilang **BURUK / naik > 50%** → langsung lanjut ke
daftar perbaikan menurut jenis kerusakannya:

```
python -m vibracheck perbaikan <jenis>
python -m vibracheck perbaikan <jenis> --status KUNING     # versi hati-hati
python -m vibracheck perbaikan --semua                       # semua jenis sekaligus
```

---

## Sebelum menyalahkan mesin (3 penyebab murah, cek ini dulu)

1. **Baut longgar** — 1–2 putaran kendor sudah cukup bikin merah.
2. **Kurang oli / oli tua** — bantalan (bearing) paling sering mati karena ini.
3. **Yang bergetar bukan mesinnya** — pipa, meja, tangga di sebelahnya.
   Sendirikan mesin, ukur ulang.

> Kalau ketiganya sudah beres tapi tetap MERAH, baru lapor pembimbing.

---

## Naik dari baseline lebih penting daripada angka besar

| Kondisi | Arti |
|---|---|
| MERAH tetapi angka **naik 5x dari kemari** | Penting, mesin memburuk cepat |
| ✅ HIJAU tetapi **naik 2× dari kemarin** | Tetap harus dicek (baut/oli) |
| ✅ HIJAU dan stabil | Aman, catat saja |

| Perhatikan **perubahan**, bukan angka tunggalnya. |

---

## Kalau ada hardware (ESP32)

```
python -m vibracheck sensor --port /dev/ttyUSB0 --rpm 1750
```
Kalau `--port` tidak tahu, cek salah satu:
`COM3`, `COM5` (Windows) atau `ls /dev/ttyUSB* /dev/ttyACM*` (Linux).

Catat juga **RPM aktual** mesin saat mengukur (dari spidometer pulsa motor),
karena semua pembanding memakai angka itu.

---

## Jangan lupa laporan PKL

```
python -m vibracheck laporan --siswa "Nama Kamu" \
        --sekolah "SMK ..." --pembimbing "Bpk/Ibu ..." --out laporan-pkl.md
```
Buka `laporan-pkl.md`, cetak, atau "Save as Word/Google Docs".

Catatan harian yang jadi dasar laporan ada di:
`~/.local/share/vibracheck/catatan.log` (dan `baseline.json`).